import os
import json
import errno
from pathlib import Path
import pwd
import shlex
import stat
import subprocess
import shutil

from .apache_security import (
    CONF_DESTINATION,
    CONF_ENABLED,
    CONF_NAME,
    remove_apache_live_access_log_filter,
    remove_apache_sudo_access,
)
from .core import register_command
from .utils import (
    MANAGER_LOCK_TMPFILES_CONFIG,
    MANAGER_LOCK_TMPFILES_CONTENT,
    resolve_venv_target,
    run_command,
)
from .installer_config import get_install_path, get_install_user, get_home_dir, load_config
from .logging_manager import get_or_create_logger, log_task_completed, log_error, log_warning

INSTALL_PATH = get_install_path()
uninstall_logger = get_or_create_logger("uninstall")
APACHE_SECURITY_REMOVED = "removed"
APACHE_SECURITY_ABSENT = "absent"
APACHE_SECURITY_RETAINED = "retained"
APACHE_SECURITY_FAILED = "failed"
EMERGENCY_START_VETO_REMOVED = "removed"
EMERGENCY_START_VETO_ABSENT = "absent"
EMERGENCY_START_VETO_RETAINED = "retained"
EMERGENCY_START_VETO_FAILED = "failed"
APACHE_PROTECTED_WEBROOT_PATHS = (
    "/var/www/html/data",
    "/var/www/html/logs",
    "/var/www/html/ramdisk",
    "/var/www/html/tmp",
    "/var/www/html/history_backups",
    "/var/www/html/live_history.txt",
    "/var/www/html/e3dc_paths.json",
    "/var/www/html/e3dc.config.txt",
    "/var/www/html/e3dc.strompreise.txt",
    "/var/www/html/e3dc.wallbox.txt",
    "/var/www/html/e3dc.wallbox.out",
)
HARDWARE_WRITER_SERVICE_NAMES = frozenset({
    "e3dc",
    "energy_manager",
    "e3dc-ha",
    "e3dc-shadow-sync",
    "e3dc-storage-manager",
    "e3dc-wallbox-manager",
    "e3dc-heizstab",
    "e3dc-climate-control",
})


def _service_unit_exists(service_name):
    unit = str(service_name).removesuffix(".service") + ".service"
    return any(
        os.path.lexists(os.path.join(base, unit))
        for base in (
            "/etc/systemd/system",
            "/run/systemd/system",
            "/lib/systemd/system",
            "/usr/lib/systemd/system",
        )
    )


def _service_is_proven_inactive(service_name):
    probe = run_command(
        "systemctl is-active " + shlex.quote(str(service_name)),
        timeout=10,
    )
    activity = str((probe or {}).get("stdout") or "").strip().lower()
    if activity in {"inactive", "failed"}:
        return True
    return activity == "unknown" and not _service_unit_exists(service_name)


def _service_is_proven_not_enabled(service_name):
    probe = run_command(
        "systemctl is-enabled " + shlex.quote(str(service_name)),
        timeout=10,
    )
    state = str((probe or {}).get("stdout") or "").strip().lower()
    if state in {"disabled", "masked", "static", "indirect", "generated", "transient"}:
        return True
    return state in {"not-found", "unknown", ""} and not _service_unit_exists(service_name)


def _remove_managed_docker_container():
    """Stoppt den einzigen Produktcontainer und beweist danach seine Abwesenheit."""

    if shutil.which("docker") is None:
        print("  ℹ Docker-CLI fehlt; kein Docker-Schritt erforderlich.")
        return True

    inspect = run_command(
        "sudo docker inspect -f '{{.State.Running}}' e3dc-control",
        timeout=30,
    )
    if not isinstance(inspect, dict):
        return False
    if not inspect.get("success"):
        listed = run_command(
            "sudo docker ps -a --filter 'name=^/e3dc-control$' --format '{{.Names}}'",
            timeout=30,
        )
        return bool(
            isinstance(listed, dict)
            and listed.get("success")
            and str(listed.get("stdout") or "").strip() == ""
        )

    running = str(inspect.get("stdout") or "").strip().lower() == "true"
    if running:
        stopped = run_command("sudo docker stop e3dc-control", timeout=60)
        if not isinstance(stopped, dict) or not stopped.get("success"):
            return False
        stopped_probe = run_command(
            "sudo docker inspect -f '{{.State.Running}}' e3dc-control",
            timeout=30,
        )
        if (
            not isinstance(stopped_probe, dict)
            or not stopped_probe.get("success")
            or str(stopped_probe.get("stdout") or "").strip().lower() != "false"
        ):
            return False

    removed = run_command("sudo docker rm e3dc-control", timeout=60)
    if not isinstance(removed, dict) or not removed.get("success"):
        return False
    final_probe = run_command(
        "sudo docker ps -a --filter 'name=^/e3dc-control$' --format '{{.Names}}'",
        timeout=30,
    )
    return bool(
        isinstance(final_probe, dict)
        and final_probe.get("success")
        and str(final_probe.get("stdout") or "").strip() == ""
    )


def remove_cron_pattern(pattern):
    """Entfernt Zeilen aus der Crontab, die das Pattern enthalten."""
    try:
        install_user = get_install_user()
        result = run_command(f"sudo -u {install_user} crontab -l", timeout=5)

        if result['success']:
            lines = result['stdout'].splitlines()
            if not any(pattern in line for line in lines):
                return None
            # Andere Cronjobs einschließlich Leerzeilen erhalten.
            new_lines = [line for line in lines if pattern not in line]

            # Wenn sich die Anzahl geändert hat, schreiben wir neu
            if len(lines) != len(new_lines):
                new_cron = "\n".join(new_lines) + "\n"
                if not new_lines:
                     # Wenn leer, crontab entfernen
                     result = run_command(f"sudo -u {install_user} crontab -r", timeout=5)
                     return bool(result and result.get("success"))
                else:
                    process = subprocess.Popen(
                        ["sudo", "-u", install_user, "crontab", "-"],
                        stdin=subprocess.PIPE,
                        text=True
                    )
                    process.communicate(input=new_cron, timeout=10)
                    return process.returncode == 0
        elif "no crontab for " in str(result.get("stderr") or "").lower():
            return None
    except Exception as e:
        log_warning("uninstall", f"Fehler beim Entfernen von Cron-Pattern '{pattern}': {e}")
    return False


def _remaining_apache_protected_webroot_paths():
    return tuple(
        path
        for path in APACHE_PROTECTED_WEBROOT_PATHS
        if os.path.lexists(path)
    )


def _apache_security_entries_safe_for_removal():
    """Akzeptiert ausschließlich den vom Produkt verwalteten Root-Vertrag."""

    destination = str(CONF_DESTINATION)
    enabled = str(CONF_ENABLED)
    if os.path.lexists(enabled):
        try:
            metadata = os.lstat(enabled)
            raw_target = os.readlink(enabled)
            resolved_target = (
                raw_target
                if os.path.isabs(raw_target)
                else os.path.join(os.path.dirname(enabled), raw_target)
            )
        except OSError:
            return False
        if (
            not stat.S_ISLNK(metadata.st_mode)
            or metadata.st_uid != 0
            or metadata.st_gid != 0
            or os.path.abspath(resolved_target) != os.path.abspath(destination)
        ):
            return False

    if os.path.lexists(destination):
        try:
            metadata = os.lstat(destination)
        except OSError:
            return False
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_uid != 0
            or metadata.st_gid != 0
            or stat.S_IMODE(metadata.st_mode) != 0o644
            or metadata.st_nlink != 1
            or metadata.st_size > 64 * 1024
        ):
            return False
    return True


def remove_apache_runtime_path_protection():
    """Deaktiviert und entfernt die Apache-Sperre als geprüfte Transaktion."""

    destination = str(CONF_DESTINATION)
    enabled = str(CONF_ENABLED)
    if not os.path.lexists(destination) and not os.path.lexists(enabled):
        if remove_apache_live_access_log_filter(
            run_command,
            reload_apache=True,
        ):
            return APACHE_SECURITY_ABSENT
        log_warning(
            "uninstall",
            "Der markierte Apache-Live-Access-Log-Filter konnte nicht sicher "
            "zurückgebaut werden.",
        )
        return APACHE_SECURITY_FAILED
    if not _apache_security_entries_safe_for_removal():
        log_warning(
            "uninstall",
            "Apache-Laufzeitpfadschutz besitzt einen unerwarteten Root-Vertrag "
            "und wurde nicht verändert.",
        )
        return APACHE_SECURITY_FAILED

    remaining_paths = _remaining_apache_protected_webroot_paths()
    if remaining_paths:
        print(
            "  ℹ Apache-Sicherheitskonfiguration bleibt unangetastet, weil "
            "geschützte Webroot-Daten erhalten bleiben."
        )
        uninstall_logger.info(
            "Apache-Sicherheitskonfiguration wegen verbleibender Webroot-Daten "
            "beibehalten: %s",
            ", ".join(remaining_paths),
        )
        return APACHE_SECURITY_RETAINED

    if not remove_apache_live_access_log_filter(
        run_command,
        reload_apache=True,
    ):
        log_warning(
            "uninstall",
            "Der markierte Apache-Live-Access-Log-Filter konnte nicht sicher "
            "zurückgebaut werden.",
        )
        return APACHE_SECURITY_FAILED

    preflight = run_command(
        "sudo /usr/sbin/apache2ctl configtest",
        timeout=30,
    )
    if not preflight.get("success"):
        log_warning(
            "uninstall",
            "Apache-Konfiguration ist bereits vor dem Rückbau ungültig; "
            "Sicherheitskonfiguration bleibt unverändert.",
        )
        return APACHE_SECURITY_FAILED

    if os.path.lexists(enabled):
        disabled = run_command(
            "sudo a2disconf " + shlex.quote(CONF_NAME.removesuffix(".conf")),
            timeout=30,
        )
        if not disabled.get("success") or os.path.lexists(enabled):
            log_warning(
                "uninstall",
                "Apache-Laufzeitpfadschutz konnte nicht sicher deaktiviert werden.",
            )
            return APACHE_SECURITY_FAILED

    if os.path.lexists(destination):
        removed = run_command(
            "sudo rm -f -- " + shlex.quote(destination),
            timeout=30,
        )
        if not removed.get("success") or os.path.lexists(destination):
            log_warning(
                "uninstall",
                "Apache-Sicherheitskonfiguration konnte nicht sicher entfernt werden.",
            )
            return APACHE_SECURITY_FAILED

    postflight = run_command(
        "sudo /usr/sbin/apache2ctl configtest",
        timeout=30,
    )
    if not postflight.get("success"):
        log_warning(
            "uninstall",
            "Apache-Konfiguration ist nach dem Rückbau ungültig.",
        )
        return APACHE_SECURITY_FAILED
    reloaded = run_command("sudo systemctl reload apache2", timeout=30)
    if not reloaded.get("success"):
        log_warning(
            "uninstall",
            "Apache konnte nach dem Rückbau der Sicherheitskonfiguration "
            "nicht neu geladen werden.",
        )
        return APACHE_SECURITY_FAILED

    print("  ✓ Apache-Laufzeitpfadschutz deaktiviert und entfernt")
    return APACHE_SECURITY_REMOVED


def remove_manager_lock_boot_contract(*, check_only=False):
    """Entfernt nur den eindeutig produktverwalteten tmpfiles-Bootvertrag.

    Die Lockdateien unter ``/run`` bleiben bis zum nächsten Neustart bestehen.
    Dadurch verliert ein unerwartet noch laufender Manager niemals seinen
    benannten Lock-Inode; ``/run`` wird beim Boot ohnehin neu aufgebaut.
    """

    path = MANAGER_LOCK_TMPFILES_CONFIG
    if not os.path.lexists(path):
        return True
    try:
        info = os.lstat(path)
        with open(path, "r", encoding="utf-8") as handle:
            content = handle.read()
    except OSError as exc:
        log_warning("uninstall", f"Manager-Lock-Bootvertrag ist nicht lesbar: {exc}")
        return False
    if (
        not stat.S_ISREG(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != 0
        or info.st_gid != 0
        or stat.S_IMODE(info.st_mode) != 0o644
        or info.st_nlink != 1
        or info.st_size > 16 * 1024
        or content != MANAGER_LOCK_TMPFILES_CONTENT
    ):
        log_warning(
            "uninstall",
            "Manager-Lock-Bootvertrag besitzt unerwartete Metadaten oder Inhalte "
            "und wurde nicht verändert.",
        )
        return False

    if check_only:
        return True

    removed = run_command("sudo rm -f -- " + shlex.quote(path), timeout=30)
    if not removed.get("success") or os.path.lexists(path):
        log_warning(
            "uninstall",
            "Manager-Lock-Bootvertrag konnte nicht sicher entfernt werden.",
        )
        return False
    print("  ✓ Manager-Lock-Bootvertrag entfernt")
    print("  ℹ Laufzeit-Lockdateien bleiben als Schutz bis zum nächsten Neustart erhalten")
    return True


def _managed_emergency_start_veto_file(
    path,
    expected_content,
    expected_mode,
    *,
    expected_uid=0,
    expected_gid=0,
):
    """Öffnet Parent und Artefakt nofollow bis zum gebundenen Unlink."""

    parent_descriptor = None
    descriptor = None
    try:
        parent_flags = (
            os.O_RDONLY
            | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_NOFOLLOW", 0)
        )
        parent_descriptor = os.open(os.fspath(path.parent), parent_flags)
        parent = os.fstat(parent_descriptor)
        if (
            not stat.S_ISDIR(parent.st_mode)
            or parent.st_uid != expected_uid
            or parent.st_gid != expected_gid
            or parent.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
        ):
            raise RuntimeError("Emergency-Artefakt-Parent ist nicht sicher gebunden")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(path.name, flags, dir_fd=parent_descriptor)
        except FileNotFoundError:
            os.close(parent_descriptor)
            return None
        before = os.fstat(descriptor)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != expected_uid
            or before.st_gid != expected_gid
            or before.st_nlink != 1
            or stat.S_IMODE(before.st_mode) != expected_mode
            or before.st_size != len(expected_content)
        ):
            raise RuntimeError("Emergency-Artefakt besitzt unerwartete Metadaten")
        content = os.read(descriptor, len(expected_content) + 1)
        after = os.fstat(descriptor)
        named_after = os.stat(
            path.name,
            dir_fd=parent_descriptor,
            follow_symlinks=False,
        )
        if not (
            content == expected_content
            and (after.st_dev, after.st_ino)
            == (named_after.st_dev, named_after.st_ino)
            and (
                before.st_dev,
                before.st_ino,
                before.st_mode,
                before.st_size,
                before.st_mtime_ns,
            )
            == (
                after.st_dev,
                after.st_ino,
                after.st_mode,
                after.st_size,
                after.st_mtime_ns,
            )
        ):
            raise RuntimeError("Emergency-Artefakt driftete beim Binden")
        return {
            "path": path,
            "parent_descriptor": parent_descriptor,
            "name": path.name,
            "device": before.st_dev,
            "inode": before.st_ino,
        }
    except Exception:
        if parent_descriptor is not None:
            os.close(parent_descriptor)
        raise
    finally:
        if descriptor is not None:
            os.close(descriptor)


def remove_inactive_emergency_start_veto(*, expected_uid=0, expected_gid=0, check_only=False):
    """Entfernt den root-eigenen Startschutz nur ohne aktiven Incident.

    Ein vorhandener Latch ist langlebiger Sicherheitszustand und bleibt samt
    Generator und statischem Drop-in ausdrücklich bestehen. Ohne Latch darf
    nach der Deinstallation dagegen kein privilegierter Produktaktor verwaisen.
    """

    from .emergency_release import (
        PERSISTENT_EMERGENCY_DROPIN_PATH,
        PERSISTENT_EMERGENCY_GENERATOR_PATH,
        emergency_latch_present,
        ensure_persistent_emergency_start_veto,
        render_persistent_emergency_generator,
        render_persistent_emergency_start_veto,
    )

    artifacts = (
        (
            PERSISTENT_EMERGENCY_DROPIN_PATH,
            render_persistent_emergency_start_veto(),
            0o644,
        ),
        (
            PERSISTENT_EMERGENCY_GENERATOR_PATH,
            render_persistent_emergency_generator(),
            0o755,
        ),
    )

    if emergency_latch_present():
        try:
            ensure_persistent_emergency_start_veto()
        except Exception as exc:
            log_warning(
                "uninstall",
                "Aktiver Emergency-Latch konnte nicht an seinen persistenten "
                f"Startschutz gebunden werden: {exc}",
            )
            return EMERGENCY_START_VETO_FAILED
        if check_only:
            return EMERGENCY_START_VETO_RETAINED
        reloaded = run_command("sudo systemctl daemon-reload", timeout=30)
        if not isinstance(reloaded, dict) or not reloaded.get("success"):
            log_warning(
                "uninstall",
                "systemd konnte den beibehaltenen Emergency-Startschutz nicht neu laden.",
            )
            return EMERGENCY_START_VETO_FAILED
        print(
            "  ℹ Emergency-Latch ist aktiv: root-eigener Startschutz und "
            "Generator bleiben absichtlich erhalten"
        )
        return EMERGENCY_START_VETO_RETAINED

    bindings = []
    try:
        for path, expected_content, expected_mode in artifacts:
            try:
                binding = _managed_emergency_start_veto_file(
                    path,
                    expected_content,
                    expected_mode,
                    expected_uid=expected_uid,
                    expected_gid=expected_gid,
                )
            except FileNotFoundError:
                binding = None
            if binding is not None:
                bindings.append(binding)

        if not bindings:
            return EMERGENCY_START_VETO_ABSENT

        if check_only:
            return EMERGENCY_START_VETO_RETAINED

        # Unmittelbar vor dem gebundenen Unlink gewinnt ein neuer Incident.
        if emergency_latch_present():
            ensure_persistent_emergency_start_veto()
            reloaded = run_command("sudo systemctl daemon-reload", timeout=30)
            if not isinstance(reloaded, dict) or not reloaded.get("success"):
                return EMERGENCY_START_VETO_FAILED
            print(
                "  ℹ Emergency-Latch entstand während der Vorprüfung; "
                "Startschutz bleibt absichtlich erhalten"
            )
            return EMERGENCY_START_VETO_RETAINED

        for binding in bindings:
            current = os.stat(
                binding["name"],
                dir_fd=binding["parent_descriptor"],
                follow_symlinks=False,
            )
            if (
                not stat.S_ISREG(current.st_mode)
                or current.st_nlink != 1
                or (current.st_dev, current.st_ino)
                != (binding["device"], binding["inode"])
            ):
                raise RuntimeError(
                    f"Emergency-Artefakt driftete vor dem Entfernen: {binding['path']}"
                )
            os.unlink(
                binding["name"],
                dir_fd=binding["parent_descriptor"],
            )

        try:
            PERSISTENT_EMERGENCY_DROPIN_PATH.parent.rmdir()
        except OSError:
            # Andere, separat verwaltete Drop-ins bleiben unangetastet.
            pass

        # Ein gleichzeitig neu entstandener Incident gewinnt immer: In diesem
        # Fall werden beide Artefakte vor dem systemd-Reload wiederhergestellt.
        if emergency_latch_present():
            ensure_persistent_emergency_start_veto()
            outcome = EMERGENCY_START_VETO_RETAINED
        else:
            outcome = EMERGENCY_START_VETO_REMOVED

        reloaded = run_command("sudo systemctl daemon-reload", timeout=30)
        if not isinstance(reloaded, dict) or not reloaded.get("success"):
            raise RuntimeError(
                "systemd-Reload nach der Emergency-Startschutz-Bereinigung fehlgeschlagen"
            )
        if outcome == EMERGENCY_START_VETO_REMOVED:
            for path, _content, _mode in artifacts:
                try:
                    os.lstat(path)
                except FileNotFoundError:
                    continue
                raise RuntimeError(f"Emergency-Artefakt blieb erhalten: {path}")
            print("  ✓ Root-eigener Emergency-Startschutz entfernt")
        else:
            print(
                "  ℹ Emergency-Latch entstand während der Deinstallation; "
                "Startschutz bleibt absichtlich erhalten"
            )
        return outcome
    except Exception as exc:
        log_warning(
            "uninstall",
            f"Emergency-Startschutz konnte nicht sicher bereinigt werden: {exc}",
        )
        return EMERGENCY_START_VETO_FAILED
    finally:
        for binding in bindings:
            os.close(binding["parent_descriptor"])


def uninstall_watchdog():
    """Entfernt Watchdog (Service, Skripte, Cron)."""
    print("\n→ Entferne Watchdog (Piguard)…")

    # Der Supervisor darf erst aus dem Bootvertrag verschwinden, wenn er
    # nachweislich gestoppt und deaktiviert ist. Sonst könnten parallel noch
    # Hardware-Writer neu gestartet werden.
    if _service_unit_exists("piguard"):
        for command in (
            "sudo systemctl stop piguard",
            "sudo systemctl disable piguard",
        ):
            result = run_command(command, timeout=10)
            if not isinstance(result, dict) or not result.get("success"):
                log_warning("uninstall", f"Watchdog-Schritt fehlgeschlagen: {command}")
                return False
        if not _service_is_proven_inactive("piguard") or not _service_is_proven_not_enabled("piguard"):
            log_warning("uninstall", "piguard ist nicht beweisbar inaktiv und deaktiviert.")
            return False
    service_path = "/etc/systemd/system/piguard.service"
    if os.path.lexists(service_path):
        info = os.lstat(service_path)
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            log_warning("uninstall", "piguard-Unit ist kein sicherer regulärer Eintrag.")
            return False
        os.remove(service_path)
        reload_result = run_command("sudo systemctl daemon-reload", timeout=30)
        if not isinstance(reload_result, dict) or not reload_result.get("success"):
            log_warning("uninstall", "systemd-Reload nach Watchdog-Entfernung fehlgeschlagen.")
            return False
        print("  ✓ Service entfernt")

    # Skripte entfernen
    for f in ["/usr/local/bin/pi_guard.sh", "/usr/local/bin/boot_notify.sh"]:
        if os.path.exists(f):
            os.remove(f)
            print(f"  ✓ {f} gelöscht")

    # Cronjobs entfernen
    if remove_cron_pattern("boot_notify.sh"):
        print("  ✓ Cronjobs bereinigt")

    uninstall_logger.info("Watchdog deinstalliert.")
    log_task_completed("Deinstallation (Watchdog)")
    return True

def uninstall_ramdisk():
    """Entfernt RAM-Disk und Live-Grabber."""
    print("\n→ Entferne RAM-Disk & Live-Status…")
    install_user = get_install_user()

    # Service stoppen und entfernen
    run_command("sudo systemctl stop e3dc-grabber", timeout=10)
    run_command("sudo systemctl disable e3dc-grabber", timeout=10)
    if os.path.exists("/etc/systemd/system/e3dc-grabber.service"):
        os.remove("/etc/systemd/system/e3dc-grabber.service")
        run_command("sudo systemctl daemon-reload")
        print("  ✓ Service 'e3dc-grabber' entfernt")

    # Screen/Prozesse killen
    run_command(f"sudo -u {install_user} screen -S live-grabber -X quit", timeout=5)
    run_command(f"sudo -u {install_user} pkill -f get_live.sh", timeout=5)

    # Unmount
    run_command("sudo umount /var/www/html/ramdisk", timeout=5)

    # fstab bereinigen
    try:
        if os.path.exists("/etc/fstab"):
            with open("/etc/fstab", "r") as f:
                lines = f.readlines()
            with open("/etc/fstab", "w") as f:
                for line in lines:
                    if "/var/www/html/ramdisk" not in line:
                        f.write(line)
            run_command("sudo systemctl daemon-reload")
            print("  ✓ fstab bereinigt")
    except Exception as e:
        print(f"  ⚠ Fehler bei fstab: {e}")

    # Skript löschen
    grabber_script = os.path.join(get_home_dir(install_user), "get_live.sh")
    if os.path.exists(grabber_script):
        os.remove(grabber_script)
        print("  ✓ get_live.sh gelöscht")

    # Cronjobs
    cron_results = [remove_cron_pattern(pattern) for pattern in ("get_live.sh", "get_live_json.php")]
    if any(result is False for result in cron_results):
        print("  ⚠ Cron-Bereinigung nicht vollständig bestätigt; Fehler beim Lesen oder Schreiben.")
    elif any(result is True for result in cron_results):
        print("  ✓ Cronjobs bereinigt")
    else:
        print("  ℹ keine Legacy-Cronjobs vorhanden")

    uninstall_logger.info("RAM-Disk deinstalliert.")
    log_task_completed("Deinstallation (RAM-Disk)")

def uninstall_diagramm():
    """Entfernt Diagramm-Skripte und Webportal."""
    print("\n→ Entferne Diagramm-System & Webportal…")

    # Cronjobs
    remove_cron_pattern("plot_soc_changes.py")
    remove_cron_pattern("backup_history.php")

    # Verwaltete Web-Privilegien vollständig entfernen. Der Launcher bleibt
    # sonst auch nach der Webportal-Deinstallation als root-Aktor zurück.
    managed_privilege_files = [
        ("/etc/sudoers.d/010_e3dc_web_git", "Sudoers (git)"),
        ("/etc/sudoers.d/010_e3dc_web_update", "Sudoers (update)"),
        ("/etc/sudoers.d/020_e3dc_services", "Sudoers (Service-Launcher)"),
        ("/usr/local/sbin/e3dc-service-control", "root-eigener Service-Launcher"),
        ("/usr/local/sbin/e3dc-web-update-launcher", "root-eigener Web-Update-Launcher"),
        ("/usr/local/sbin/e3dc-runtime-permissions-repair", "root-eigener Rechte-Launcher"),
        ("/etc/e3dc-control/runtime_permissions_contract.json", "root-eigener Rechtevertrag"),
        ("/usr/local/sbin/e3dc-module-installer", "root-eigener Modul-Launcher"),
        ("/etc/e3dc-control/module_installer_contract.json", "root-eigener Modulvertrag"),
    ]
    for path, label in managed_privilege_files:
        if os.path.lexists(path):
            os.remove(path)
            print(f"  ✓ {label} entfernt")

    module_code_root = "/etc/e3dc-control/module-installer"
    if os.path.lexists(module_code_root):
        if os.path.islink(module_code_root):
            os.unlink(module_code_root)
        else:
            shutil.rmtree(module_code_root)
    for warning in remove_apache_sudo_access():
        log_warning("uninstall", warning)
    apache_security_cleanup = remove_apache_runtime_path_protection()

    # Python Skripte im Install-Ordner
    for f in ["plot_soc_changes.py", "plot_live_history.py"]:
        p = os.path.join(INSTALL_PATH, f)
        if os.path.exists(p):
            os.remove(p)
            print(f"  ✓ {f} gelöscht")

    uninstall_logger.info("Diagramm-System deinstalliert.")
    log_task_completed("Deinstallation (Diagramm)")
    return apache_security_cleanup

def uninstall_service(*, check_only=False):
    """Entfernt E3DC Systemd Service und Zusatz-Dienste."""
    if not check_only:
        print("\n→ Entferne E3DC-Control und Zusatz-Dienste…")
    install_user = get_install_user()

    # Stop & Disable aller E3DC-bezogenen Dienste
    services_to_remove = [
        "e3dc",
        "energy_manager",
        "e3dc-lux-live",
        "e3dc-ha",
        "e3dc-shadow-sync",
        "e3dc-notifier",
        "e3dc-websocket",
        "e3dc-mqtt-hub",
        "e3dc-bluelink",
        "e3dc-weather-manager",
        "e3dc-forecast-evidence",
        "e3dc-storage-simulator",
        "e3dc-storage-manager",
        "e3dc-epex-manager",
        "e3dc-wallbox-manager",
        "e3dc-live",       # RSCP Python-Dienst
        "e3dc-heizstab",   # Heizstab/Shelly Manager (wp_type=2/3)
        "e3dc-climate-live", # Klimaanlage read-only Messdienst
        "e3dc-climate-control", # Klimaanlage Status und Automatik (Anzeige)
        "e3dc-idm-live",   # IDM Modbus Daemon (Legacy)
        "e3dc-stiebel-live", # Stiebel ISG Live Daemon
        "e3dc-dimplex-live", # Dimplex WPM Live Daemon
        "e3dc-matter-bridge", # Matter Bridge
    ]
    supervisors = ("piguard", "e3dc-watchdog", "e3dc-ha")
    quiesce_order = tuple(dict.fromkeys((*supervisors, *services_to_remove)))
    existing_services = tuple(
        service for service in quiesce_order if _service_unit_exists(service)
    )

    unit_preimages = []
    for srv in services_to_remove:
        srv_file = f"/etc/systemd/system/{srv}.service"
        if not os.path.lexists(srv_file):
            continue
        info = os.lstat(srv_file)
        if (
            stat.S_ISLNK(info.st_mode)
            or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
        ):
            log_warning("uninstall", f"Unsicherer Unit-Eintrag bleibt erhalten: {srv_file}")
            return False
        unit_preimages.append((srv, srv_file, info.st_dev, info.st_ino))

    if remove_manager_lock_boot_contract(check_only=True) is not True:
        return False
    if remove_inactive_emergency_start_veto(check_only=True) == EMERGENCY_START_VETO_FAILED:
        return False
    if check_only:
        return True

    # Phase 1: erst alle Supervisoren und Writer stilllegen. Vor diesem
    # vollständigen Nachweis wird keine einzige Unit-Datei entfernt.
    for srv in existing_services:
        for command in (
            f"sudo systemctl stop {shlex.quote(srv)}",
            f"sudo systemctl disable {shlex.quote(srv)}",
        ):
            result = run_command(command, timeout=15)
            if not isinstance(result, dict) or not result.get("success"):
                log_warning("uninstall", f"Dienst konnte nicht stillgelegt werden: {srv}")
                return False
        if not _service_is_proven_inactive(srv) or not _service_is_proven_not_enabled(srv):
            log_warning(
                "uninstall",
                f"{srv} ist nicht beweisbar inaktiv und deaktiviert.",
            )
            return False

    for writer in HARDWARE_WRITER_SERVICE_NAMES:
        if not _service_is_proven_inactive(writer):
            log_warning("uninstall", f"Hardware-Writer bleibt aktiv: {writer}")
            return False

    # Phase 2: nur die zuvor gebundenen Unit-Inodes entfernen.
    for srv, srv_file, expected_dev, expected_ino in unit_preimages:
        current = os.lstat(srv_file)
        if (current.st_dev, current.st_ino) != (expected_dev, expected_ino):
            log_warning("uninstall", f"Unit wechselte vor dem Entfernen: {srv_file}")
            return False
        os.remove(srv_file)
        if os.path.lexists(srv_file):
            return False
        print(f"  ✓ Service-Datei entfernt: {srv}.service")

    reload_result = run_command("sudo systemctl daemon-reload", timeout=30)
    if not isinstance(reload_result, dict) or not reload_result.get("success"):
        log_warning("uninstall", "systemd-Reload nach Unit-Entfernung fehlgeschlagen.")
        return False
    emergency_cleanup = remove_inactive_emergency_start_veto()
    if emergency_cleanup == EMERGENCY_START_VETO_FAILED:
        return False
    manager_lock_cleanup_ok = remove_manager_lock_boot_contract()
    if not manager_lock_cleanup_ok:
        return False

    # Screen killen
    run_command(f"sudo -u {install_user} screen -S E3DC -X quit", timeout=5)

    # Startskript weg
    sh_path = os.path.join(INSTALL_PATH, "E3DC.sh")
    if os.path.exists(sh_path):
        os.remove(sh_path)
        print("  ✓ E3DC.sh entfernt")

    # Legacy Cronjob entfernen (falls vorhanden)
    if remove_cron_pattern("E3DC.sh"):
        print("  ✓ Legacy Cronjob entfernt")

    cleanup_ok = bool(
        manager_lock_cleanup_ok
        and emergency_cleanup != EMERGENCY_START_VETO_FAILED
    )
    if cleanup_ok:
        uninstall_logger.info("E3DC und Zusatz-Services deinstalliert.")
        log_task_completed("Deinstallation (Services)")
    else:
        log_warning(
            "uninstall",
            "Service-Deinstallation besitzt einen offenen Manager-/Lock-Bootvertrag.",
        )
    return cleanup_ok


def uninstall_system_packages():
    """Entfernt die installierten System-Pakete."""
    print("\n→ Entferne System-Pakete…")

    packages = [
        "curl", "jq", "python3-bs4", "git", "screen",
        "apache2", "php", "php-curl", "python3-pip", "python3-venv",
        "python3-plotly", "libjpeg-dev", "zlib1g-dev",
        "libcurl4-openssl-dev", "libssl-dev",
        "libmosquitto-dev", "libjsoncpp-dev",
        "libsqlite3-dev", "build-essential", "cmake",
        "nodejs", "npm", "avahi-utils",
        "mosquitto", "mosquitto-clients"
    ]

    print("  → Folgende Pakete werden entfernt:")
    print("  " + ", ".join(packages))

    if input("\n  Fortfahren? (j/n): ").strip().lower() != 'j':
        print("→ Übersprungen.")
        return

    # Autoremove, um Abhängigkeiten zu bereinigen
    run_command("sudo apt-get -y autoremove --purge " + " ".join(packages), timeout=300)

    print("✓ System-Pakete entfernt.")
    uninstall_logger.info("System-Pakete deinstalliert.")
    log_task_completed("Deinstallation (System-Pakete)")


def uninstall_venv(*, check_only=False):
    """Entfernt das Python Virtual Environment."""
    try:
        install_user = get_install_user()
        account = pwd.getpwnam(install_user)
        venv_name, venv_path = resolve_venv_target(install_user)
    except Exception as exc:
        print(f"  ✗ venv-Ziel ist nicht vertrauensgebunden: {exc}")
        return False

    home_dir = os.path.realpath(account.pw_dir)
    normalized_venv = os.path.abspath(venv_path)
    if (
        os.path.dirname(normalized_venv) != home_dir
        or os.path.basename(normalized_venv) != venv_name
        or venv_name in {"", ".", ".."}
        or os.sep in venv_name
    ):
        print("  ✗ venv liegt nicht als direkter Child im gebundenen passwd-Home.")
        return False
    venv_path = normalized_venv

    if not check_only:
        print(f"\n→ Entferne Python venv ({venv_path})…")

    if os.path.lexists(venv_path):
        try:
            before = os.lstat(venv_path)
            if (
                stat.S_ISLNK(before.st_mode)
                or not stat.S_ISDIR(before.st_mode)
                or before.st_uid != account.pw_uid
            ):
                raise RuntimeError("venv ist kein benutzereigenes echtes Verzeichnis")
            if check_only:
                return True
            current = os.lstat(venv_path)
            if (current.st_dev, current.st_ino) != (before.st_dev, before.st_ino):
                raise RuntimeError("venv wechselte vor der Löschung")
            result = run_command(
                "sudo -u "
                + shlex.quote(install_user)
                + " /usr/bin/rm -rf -- "
                + shlex.quote(venv_path),
                timeout=300,
            )
            if not isinstance(result, dict) or not result.get("success") or os.path.lexists(venv_path):
                raise RuntimeError("venv konnte unter der Installations-UID nicht entfernt werden")
            print(f"  ✓ {venv_path} gelöscht")
            uninstall_logger.info(f"venv entfernt: {venv_path}")
        except Exception as e:
            print(f"  ✗ Fehler beim Löschen: {e}")
            log_error("uninstall", f"Fehler beim Löschen von venv: {e}", e)
            return False
    else:
        print("  ℹ️  Kein venv gefunden.")

    if check_only:
        return True
    log_task_completed("Deinstallation (venv)")
    return True


INSTANCE_ROLE_PATH = Path("/etc/e3dc-control/instance_role.json")


def _bind_instance_role():
    """Bindet den root-eigenen Rollenanker vor jeder Dienststilllegung."""
    if not os.path.lexists(INSTANCE_ROLE_PATH):
        return None
    parent_fd = os.open(INSTANCE_ROLE_PATH.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    descriptor = None
    try:
        parent = os.fstat(parent_fd)
        if parent.st_uid != 0 or parent.st_mode & 0o022:
            raise RuntimeError("Rollenanker-Verzeichnis ist nicht root-eigen und schreibgeschützt")
        descriptor = os.open(INSTANCE_ROLE_PATH.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent_fd)
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1 or info.st_mode & 0o022 or info.st_size > 65536:
            raise RuntimeError("Rollenanker besitzt unsichere Metadaten")
        content = os.read(descriptor, 65537)
        data = json.loads(content.decode("utf-8"))
        role = data.get("mode") if isinstance(data, dict) else None
        if role not in {"off", "master", "slave", "shadow"}:
            raise RuntimeError("Rollenanker enthält keine gültige Rolle")
        identity = (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        named = os.stat(INSTANCE_ROLE_PATH.name, dir_fd=parent_fd, follow_symlinks=False)
        if (named.st_dev, named.st_ino) != identity[:2]:
            raise RuntimeError("Rollenanker wechselte beim Binden")
        return {"parent_fd": parent_fd, "descriptor": descriptor, "identity": identity,
                "parent_identity": (parent.st_dev, parent.st_ino), "role": role}
    except Exception:
        if descriptor is not None:
            os.close(descriptor)
        os.close(parent_fd)
        raise


def _remove_bound_instance_role(binding):
    """Entfernt nur den vor der Stilllegung gebundenen Anker ohne laufenden Writer."""
    if binding is None:
        return True
    if not all(_service_is_proven_inactive(name) for name in HARDWARE_WRITER_SERVICE_NAMES):
        raise RuntimeError("Ein Writer ist aktiv; Rollenanker bleibt erhalten")
    info = os.stat(INSTANCE_ROLE_PATH.name, dir_fd=binding["parent_fd"], follow_symlinks=False)
    identity = (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    parent = os.lstat(INSTANCE_ROLE_PATH.parent)
    if identity != binding["identity"] or (parent.st_dev, parent.st_ino) != binding["parent_identity"]:
        raise RuntimeError("Rollenanker oder Verzeichnis wechselte; Entfernung abgebrochen")
    os.unlink(INSTANCE_ROLE_PATH.name, dir_fd=binding["parent_fd"])
    binding["file_removed"] = True
    print("  ✓ Rollenanker entfernt: /etc/e3dc-control/instance_role.json")
    _remove_empty_instance_role_parent(binding)
    return True


def _remove_empty_instance_role_parent(binding):
    """Räumt nur das gebundene Verzeichnis ab, wenn keine anderen Dateien bleiben."""
    if binding is None or not os.path.lexists(INSTANCE_ROLE_PATH.parent):
        return True
    parent = os.lstat(INSTANCE_ROLE_PATH.parent)
    if (parent.st_dev, parent.st_ino) != binding["parent_identity"]:
        raise RuntimeError("Rollenanker-Verzeichnis wechselte; Bereinigung abgebrochen")
    try:
        os.rmdir(INSTANCE_ROLE_PATH.parent)
    except OSError as exc:
        if exc.errno != errno.ENOTEMPTY:
            raise
    return True


def _preflight_full_removal():
    """Prüft erkennbare Abbruchgründe, bevor ein Dienst gestoppt wird."""
    if uninstall_venv(check_only=True) is not True or uninstall_service(check_only=True) is not True:
        return False
    watchdog_unit = "/etc/systemd/system/piguard.service"
    if os.path.lexists(watchdog_unit):
        info = os.lstat(watchdog_unit)
        if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_nlink != 1:
            log_warning("uninstall", "Unsichere Watchdog-Unit bleibt erhalten.")
            return False
    if not _apache_security_entries_safe_for_removal():
        log_warning("uninstall", "Unsicherer Apache-Laufzeitpfadschutz bleibt erhalten.")
        return False
    if os.path.lexists(str(CONF_DESTINATION)) or os.path.lexists(str(CONF_ENABLED)):
        checked = run_command("sudo /usr/sbin/apache2ctl configtest", timeout=30)
        if not isinstance(checked, dict) or not checked.get("success"):
            log_warning("uninstall", "Apache-Konfiguration ist vor der Vollentfernung ungültig.")
            return False
    return True


def uninstall_full():
    """Komplette Deinstallation."""
    print("\n=== Vollständige Deinstallation ===\n")
    print("ACHTUNG: Dieser Vorgang entfernt ALLE zugehörigen Komponenten,")
    print("inklusive Webportal, Datenbanken und System-Pakete.")

    if input("Wirklich ALLES entfernen? (j/n): ").strip().lower() != "j":
        return

    delete_data = False
    if input("\nAuch Verlaufsdaten und Web-Backups unter /var/www/html dauerhaft löschen? (j/n): ").strip().lower() == "j":
        delete_data = True

    binding = None
    try:
        try:
            binding = _bind_instance_role()
        except Exception as exc:
            print(f"✗ Deinstallation vor jeder Änderung abgebrochen: {exc}. "
                  f"Datei {INSTANCE_ROLE_PATH} prüfen; Vollentfernung danach erneut starten.")
            return False
        if binding and binding["role"] != "off":
            print(f"  ℹ Rolle {binding['role']}: Vollentfernung löst die lokale Rollenbindung nach der Writer-Stilllegung.")
        if _preflight_full_removal() is not True:
            print("✗ Vorprüfung fehlgeschlagen; Dienste und Units bleiben erhalten.")
            return False
        print("\n→ Beende und entferne Docker Container (falls vorhanden)…")
        if not _remove_managed_docker_container():
            print("  ✗ Docker-Container ist nicht beweisbar gestoppt und entfernt.")
            return False
        print("  ✓ Docker-Schritt abgeschlossen")

        return _uninstall_full_after_preflight(delete_data, binding)
    except Exception as exc:
        print(f"✗ Deinstallation abgebrochen: {exc}")
        return False
    finally:
        if binding:
            os.close(binding["descriptor"])
            os.close(binding["parent_fd"])


def _uninstall_full_after_preflight(delete_data, binding):
    # Reihenfolge optimiert:
    if uninstall_watchdog() is not True:
        print("\n✗ Deinstallation abgebrochen: Watchdog/Supervisor blieb offen.\n")
        return False
    service_cleanup_ok = uninstall_service()
    if service_cleanup_ok is not True:
        print(
            "\n✗ Deinstallation abgebrochen: Mindestens ein Hardware-Writer "
            "ist nicht beweisbar inaktiv und deaktiviert.\n"
        )
        return False

    role_cleanup_pending = False
    try:
        _remove_bound_instance_role(binding)
    except (RuntimeError, OSError) as exc:
        role_cleanup_pending = True
        target = (f"Verzeichnis {INSTANCE_ROLE_PATH.parent}"
                  if binding and binding.get("file_removed") else f"Datei {INSTANCE_ROLE_PATH}")
        print(f"  ⚠ Rollenanker-Bereinigung nicht abgeschlossen: {exc}. "
              f"{target} nach Abschluss prüfen.")

    uninstall_ramdisk()

    # Webportal ohne Nachfrage entfernen (Data-Ordner ausnehmen, falls er nicht gelöscht werden soll)
    print("\n→ Entferne Webportal…")
    if not delete_data:
        # Dieselben persistenten Dateien schützen wie der Apache-Laufzeitpfadschutz.
        exclusions = " ".join("! -name " + shlex.quote(os.path.basename(path)) for path in APACHE_PROTECTED_WEBROOT_PATHS)
        run_command("sudo find /var/www/html/ -mindepth 1 -maxdepth 1 " + exclusions + " -exec rm -rf {} +", timeout=20)
        print("  ✓ Webverzeichnis geleert (Daten/Backups wurden behalten!)")
    else:
        run_command("sudo rm -rf /var/www/html/*", timeout=20)
        run_command(
            "sudo rm -rf /var/lib/e3dc-control/forecast-evidence",
            timeout=20,
        )
        print("  ✓ Webverzeichnis vollständig geleert")
        print("  ✓ Private Rohdaten der PV-Prognosediagnose gelöscht")

    apache_security_cleanup = uninstall_diagramm()
    if apache_security_cleanup == APACHE_SECURITY_FAILED:
        print("\n✗ Deinstallation wegen offenem Apache-Sicherheitsvertrag abgebrochen.\n")
        return False
    # Die spätere Diagramm-Bereinigung entfernt auch den Modul-Installer im Rollenordner.
    if not role_cleanup_pending:
        try:
            _remove_empty_instance_role_parent(binding)
        except (RuntimeError, OSError) as exc:
            role_cleanup_pending = True
            print(f"  ⚠ Rollenverzeichnis-Bereinigung nicht abgeschlossen: {exc}. "
                  f"Verzeichnis {INSTANCE_ROLE_PATH.parent} nach Abschluss prüfen.")
    if uninstall_venv() is not True:
        print("\n✗ Deinstallation wegen unsicherem oder nicht löschbarem venv abgebrochen.\n")
        return False

    # System-Pakete deinstallieren
    uninstall_system_packages()

    # Config & Binary
    print("\n→ Programmdateien & Konfiguration:")
    if os.path.exists(INSTALL_PATH):
        if not delete_data:
            print("  ℹ️ Installationsordner ({}) wird wegen gewählter Datensicherung nicht komplett gelöscht.".format(INSTALL_PATH))
            # Optional nur gewisse Dateien löschen
        else:
            shutil.rmtree(INSTALL_PATH, ignore_errors=True)
            print("  ✓ Installationsordner gelöscht")

    if role_cleanup_pending:
        print(f"  ℹ Rollenbindung nicht vollständig entfernt: {INSTANCE_ROLE_PATH}")
    if apache_security_cleanup == APACHE_SECURITY_RETAINED:
        print(
            "\n✓ Deinstallation abgeschlossen. Der Apache-Laufzeitpfadschutz "
            "bleibt für die bewusst erhaltenen Webroot-Daten aktiv.\n"
        )
    else:
        print("\n✓ Deinstallation abgeschlossen.\n")
    log_task_completed("Vollständige Deinstallation")
    return True


def uninstall_menu():
    """Menü für Deinstallation."""
    print("\n=== Deinstallation ===")
    print("1. Alles entfernen (Full Uninstall)")
    print("2. Nur Watchdog entfernen")
    print("3. Nur RAM-Disk & Live-Status entfernen")
    print("4. Nur Diagramm & Webportal entfernen")
    print("5. Nur E3DC-Service & Zusatz-Dienste entfernen")
    print("6. Nur Python venv entfernen")
    print("7. Abbrechen")

    choice = input("Auswahl: ").strip()

    if choice in {"2", "3", "4", "5", "6"}:
        prompt = ("Alle Regler werden gestoppt und ihre Units entfernt. Fortfahren? (j/N): "
                  if choice == "5" else "Gewählte Komponenten wirklich entfernen? (j/N): ")
        if input(prompt).strip().lower() != "j":
            print("Abbruch; Komponenten bleiben erhalten.")
            return None
    if choice == "1": return uninstall_full()
    elif choice == "2": return uninstall_watchdog()
    elif choice == "3": return uninstall_ramdisk()
    elif choice == "4": return uninstall_diagramm()
    elif choice == "5": return uninstall_service()
    elif choice == "6": return uninstall_venv()
    else: print("Abbruch.")

register_command("29", "Deinstallation", uninstall_menu, sort_order=29)
