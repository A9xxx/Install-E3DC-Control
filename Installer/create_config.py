import contextlib
import getpass
import hashlib
import io
import math
import os
import pwd
import time

from .core import register_command
from .location_defaults import DEFAULT_LATITUDE, DEFAULT_LONGITUDE
from .installer_config import (
    get_home_dir,
    get_install_path,
    get_user_ids,
    get_www_data_gid,
)
from .logging_manager import get_or_create_logger, log_task_completed, log_error, log_warning
from .secure_file_transaction import (
    atomic_write_bound_file,
    exclusive_transaction_lock,
    read_bound_regular_file,
    restore_bound_file,
    snapshot_bound_file,
    snapshots_match,
)

config_logger = get_or_create_logger("config")
_MAX_CONFIG_BYTES = 4 * 1024 * 1024
_CONFIG_LOCK = "e3dc-product-config.lock"


def _resolve_config_authority(*, install_path=None, install_user=None):
    """Bindet Wizard und Ziel an Benutzer, passwd-Home und laufenden Release-Root."""

    bootstrap_user = str(os.environ.get("E3DC_BOOTSTRAP_USER") or "").strip()
    user = str(install_user or bootstrap_user).strip()
    if not user or user in {"root", "www-data"}:
        raise RuntimeError("Ein normaler Installationsbenutzer ist nicht gebunden")
    if bootstrap_user and bootstrap_user != user:
        raise RuntimeError(
            "Expliziter Installationsbenutzer widerspricht dem Bootstrap-Nutzer"
        )
    try:
        account = pwd.getpwnam(user)
    except KeyError as exc:
        raise RuntimeError("Der gebundene Installationsbenutzer existiert nicht") from exc

    home_dir = get_home_dir(user)
    if home_dir != str(account.pw_dir or "").strip():
        raise RuntimeError("Das passwd-Home des Installationsbenutzers ist nicht eindeutig")

    module_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    requested_root = str(install_path or get_install_path(user) or "").strip()
    if (
        not os.path.isabs(requested_root)
        or os.path.abspath(requested_root) != requested_root
        or os.path.realpath(requested_root) != requested_root
        or requested_root != module_root
        or os.path.realpath(module_root) != module_root
    ):
        raise RuntimeError(
            "Konfigurationsziel entspricht nicht dem laufenden Produktroot"
        )

    uid, _ = get_user_ids(user)
    gid = get_www_data_gid()
    return {
        "install_user": user,
        "home_dir": home_dir,
        "install_path": requested_root,
        "config_path": os.path.join(requested_root, "e3dc.config.txt"),
        "uid": int(uid),
        "gid": int(gid),
    }


def _project_config_payload(payload, authority, *, source_snapshot=None):
    """Projiziert exakt diese Bytes mit Readback und semantischem Rollback."""

    if not isinstance(payload, bytes) or len(payload) > _MAX_CONFIG_BYTES:
        raise RuntimeError("Konfigurationsbytes liegen außerhalb des Größenvertrags")
    target = str(authority["config_path"])
    uid = int(authority["uid"])
    gid = int(authority["gid"])
    payload_sha = hashlib.sha256(payload).hexdigest()

    with exclusive_transaction_lock(_CONFIG_LOCK):
        if (
            source_snapshot is not None
            and str(source_snapshot.get("path") or "") == target
        ):
            preimage = source_snapshot
        else:
            preimage = snapshot_bound_file(
                target,
                allow_missing=True,
                max_bytes=_MAX_CONFIG_BYTES,
            )
        committed = None
        try:
            committed = atomic_write_bound_file(
                target,
                payload,
                uid=uid,
                gid=gid,
                mode=0o640,
                expected_snapshot=preimage,
                max_existing_bytes=_MAX_CONFIG_BYTES,
            )
            readback = read_bound_regular_file(
                target,
                expected_uid=uid,
                expected_gid=gid,
                max_bytes=_MAX_CONFIG_BYTES,
            )
            if (
                not snapshots_match(readback, committed, exact_metadata=True)
                or readback.get("sha256") != payload_sha
                or readback.get("payload") != payload
                or readback.get("mode") != 0o640
            ):
                raise RuntimeError("Konfigurations-Readback weicht vom Commit ab")
            return readback
        except Exception as exc:
            try:
                current = snapshot_bound_file(
                    target,
                    allow_missing=True,
                    max_bytes=_MAX_CONFIG_BYTES,
                )
            except Exception:
                raise RuntimeError(
                    "Konfigurationsrollback ist wegen nicht bindbarem Zieldrift gesperrt"
                ) from exc

            if snapshots_match(current, preimage, exact_metadata=True):
                raise
            ours = bool(
                current.get("exists")
                and current.get("kind") == "regular"
                and current.get("sha256") == payload_sha
                and current.get("uid") == uid
                and current.get("gid") == gid
                and current.get("mode") == 0o640
            )
            if committed is not None and snapshots_match(
                current,
                committed,
                exact_metadata=False,
            ):
                ours = True
            if not ours:
                raise RuntimeError(
                    "Konfigurationsrollback ist wegen Fremddrift gesperrt"
                ) from exc

            restored = restore_bound_file(
                preimage,
                expected_current=current,
                max_bytes=_MAX_CONFIG_BYTES,
            )
            if preimage.get("exists"):
                rollback_ok = bool(
                    restored.get("exists")
                    and restored.get("kind") == "regular"
                    and restored.get("sha256") == preimage.get("sha256")
                    and restored.get("uid") == preimage.get("uid")
                    and restored.get("gid") == preimage.get("gid")
                    and restored.get("mode") == preimage.get("mode")
                )
            else:
                rollback_ok = not restored.get("exists")
            if not rollback_ok:
                raise RuntimeError("Konfigurationsrollback blieb unvollständig") from exc
            raise


def ask(prompt, default=None, headless=False):
    """Fragt Benutzer mit Standardwert ab."""
    if headless:
        return default
    vorschlag = f" [{default}]" if default not in (None, "") else ""
    value = input(f"{prompt}{vorschlag}: ").strip()
    return value if value else default


def write_param(f, key, value, enabled=True):
    """Schreibt einen Parameter aktiv oder auskommentiert."""
    prefix = "" if enabled else "#"
    f.write(f"{prefix}{key} = {value}\n")


def copy_existing_config(*, install_path=None, install_user=None):
    """Kopiert eine vorhandene e3dc.config.txt in den Zielordner."""
    print("\n--- Vorhandene Konfiguration kopieren ---\n")
    config_logger.info("Versuche, eine vorhandene Konfiguration zu kopieren.")

    try:
        authority = _resolve_config_authority(
            install_path=install_path,
            install_user=install_user,
        )
    except Exception as exc:
        print(f"✗ Konfigurationskontext ist nicht vertrauenswürdig: {exc}")
        log_error("create_config", "Konfigurationskontext konnte nicht gebunden werden", exc)
        return False

    default_source = os.path.join(
        authority["home_dir"],
        "Install",
        "e3dc.config.txt",
    )
    source_path = ask("Pfad zur vorhandenen e3dc.config.txt", default_source)
    source_path = str(source_path or "").strip()
    if (
        not os.path.isabs(source_path)
        or os.path.normpath(source_path) != source_path
    ):
        print(f"✗ Der Quellpfad muss absolut und kanonisch sein: {source_path}")
        log_warning(
            "create_config",
            f"Nicht kanonischer Quellpfad für Konfigurationsdatei: {source_path}",
        )
        return False

    try:
        source_snapshot = read_bound_regular_file(
            source_path,
            expected_uid=authority["uid"],
            max_bytes=_MAX_CONFIG_BYTES,
        )
        if int(source_snapshot.get("mode") or 0) & 0o022:
            raise RuntimeError(
                "Konfigurationsquelle ist gruppen- oder weltbeschreibbar"
            )
        _project_config_payload(
            source_snapshot["payload"],
            authority,
            source_snapshot=source_snapshot,
        )
        print(
            f"✓ Datei sicher projiziert: {source_path} → "
            f"{authority['config_path']}"
        )
        config_logger.info(
            "Konfigurationsdatei sicher projiziert von %s nach %s",
            source_path,
            authority["config_path"],
        )

        print(f"\n✓ Konfiguration erfolgreich kopiert und installiert!\n")
        log_task_completed("Konfiguration erstellen", details="Vorhandene Konfiguration kopiert")
        return True

    except Exception as e:
        print(f"✗ Fehler beim Kopieren der Datei: {e}")
        log_error("create_config", f"Fehler beim Kopieren der Konfigurationsdatei: {e}", e)
        return False


def _standard_konfiguration():
    """Vorgaben der Grundkonfiguration; die Konsole fragt sie nicht ab, der Browser stellt sie ein."""
    return {
        # Direktvermarktung
        "dv": "0", "dvwbkwh": "30", "dvmp": "60",
        # Verbindung zum E3DC
        "server_ip": "", "server_port": "5033", "user": "", "password": "", "aes": "",
        # Leistungs- und Speicherparameter
        "wrleistung": "11700", "speichergroesse": "15", "speicherEV": "80", "speicherETA": "0.97",
        "einspeiselimit": "10.3", "unload": "65", "ladeschwelle": "70", "ladeende": "85",
        "ladeende2": "91", "Ladeende2rampe": "2", "maximumLadeleistung": "12500",
        "powerfaktor": "1.75", "rb": "7", "re": "12.5", "le": "14.2",
        # Wallbox: 32 A nur nach bewusster Auswahl im Browser; die Vorgabe bleibt beim
        # verbreiteten und konservativen 16-A-Vertrag.
        "wallbox": "0", "wbmode": "4", "wbminlade": "1200", "wbminSoC": "85",
        "wbmaxladestrom": "16", "wbminladestrom": "6", "wbhour": "0", "Wbvon": "22", "Wbbis": "6",
        # Wärmepumpe und Heizstab
        "WP": False, "shellyem_ip": "", "WPHeizlast": "", "WPHeizgrenze": "", "WPLeistung": "",
        "WPMin": "", "WPMax": "", "heizstab": "0", "heizstab_ip": "",
        # Awattar
        "awattar": True, "awmwst": "19", "awnebenkosten": "15.915", "awaufschlag": "10",
        "awland": "de",
        # OpenMeteo und Prognose
        "openmeteo": True,
        "hoehe": str(DEFAULT_LATITUDE),
        "laenge": str(DEFAULT_LONGITUDE),
        "forecast1": "35/0/10.0", "forecast2_enabled": False, "forecast2": "",
        "forecast3_enabled": False, "forecast3": "",
        "ForecastSoc": "1.2", "ForecastConsumption": "1", "ForecastReserve": "5",
        # Telegram
        "telegram_token": "", "telegram_chat_id": "", "telegram_stats_enable": "0",
        "telegram_weekly_enable": "1",
    }


_RSCP_PASSWORT_WEG = (
    "Das RSCP-Passwort steht am E3DC-Display unter Hauptmenü › Personalisieren › Benutzerprofil;\n"
    "mit dem Pfeil auf Seite 2 blättern, dort „RSCP-Passwort (mind. 6 Zeichen)“."
)
# Vorschlag für den Benutzer: das Gerätekonto local.user meldet sich ohne Portal-Zugangsdaten an.
_BENUTZER_VORSCHLAG = "local.user"
_BENUTZER_WEG = (
    "Als Benutzer ist „local.user“ vorgeschlagen; sein Passwort steht auf derselben Seite unter dem\n"
    "RSCP-Passwort („Benutzerpasswort für den offline RSCP Benutzer (local.user)“).\n"
    "Geräte ohne dieses Feld: stattdessen E-Mail und Passwort des E3DC-Portals eintragen."
)
# Startwert des bestehenden Schalters „Speicherregelung aktiv“ (storage_regulation_enabled, fehlt = an).
_SPEICHERREGELUNG_FRAGE = "Speicherregelung gleich einschalten? [J/n]: "
_SPEICHERREGELUNG_WEG = "im Browser über das Zahnrad, oben der Schalter „Speicherregelung aktiv“"
_VERBINDUNG_MELDUNG = {
    "nicht_erreichbar": (
        "✗ Der E3DC ist unter dieser Adresse nicht erreichbar.\n"
        "  IP-Adresse (steht in der Geräteliste des Routers) und Port prüfen; E3DC und dieses Gerät\n"
        "  müssen im selben Netz sein."
    ),
    "rscp_passwort": (
        "✗ Das RSCP-Passwort (AES-Passwort) passt nicht: Der E3DC hat die verschlüsselte Verbindung\n"
        "  nicht angenommen.\n"
        "  " + _RSCP_PASSWORT_WEG.replace("\n", "\n  ") + "\n"
        "  Achtung: Das „Passwort“ auf Seite 1 gehört zur Bildschirmsperre und ist nicht das RSCP-Passwort."
    ),
    "anmeldung": (
        "✗ Benutzer oder Passwort falsch: Der E3DC hat die Anmeldung abgelehnt.\n"
        "  Bei „local.user“ das Passwort von der zweiten Seite des Benutzerprofils eingeben (unter dem\n"
        "  RSCP-Passwort); bei Geräten ohne dieses Feld E-Mail und Passwort des E3DC-Portals."
    ),
}
# Je Fehlerart fragt der Installer nur die Angaben neu ab, die ihn verursachen können.
_VERBINDUNG_NACHFRAGE = {
    "nicht_erreichbar": ("adresse",),
    "rscp_passwort": ("rscp",),
    "anmeldung": ("benutzer",),
}
_ANMELDUNG_ABGELEHNT = "RSCP-Authentifizierung fehlgeschlagen"


def e3dc_verbindung_pruefen(server_ip, server_port, user, password, aes):
    """Meldet sich einmal am E3DC an; gesendet wird nur die Anmeldung, geschrieben wird nichts.

    Rückgabe (ergebnis, verbindung): "ok" mit offener, angemeldeter Verbindung, sonst
    "nicht_erreichbar", "rscp_passwort" oder "anmeldung" und None. Ein falsches RSCP-Passwort
    trennt der E3DC ohne Antwort, einen falschen Benutzer oder ein falsches Passwort
    beantwortet er mit Anmeldestufe 0.
    """
    from .rscp_client import RscpConnection

    try:
        port = int(str(server_port).strip())
        if not 0 < port < 65536:
            raise ValueError("Port außerhalb des gültigen Bereichs")
    except (TypeError, ValueError):
        return "nicht_erreichbar", None
    try:
        verbindung = RscpConnection(str(server_ip or "").strip(), port, str(aes or ""))
    except ValueError:
        # Zeichen außerhalb von Latin-1 taugen nicht als RSCP-Schlüssel.
        return "rscp_passwort", None
    try:
        verbindung.connect()
    except (OSError, ValueError, OverflowError):
        verbindung.close()
        return "nicht_erreichbar", None
    try:
        verbindung.authenticate(str(user or ""), str(password or ""))
    except ConnectionError as exc:
        if str(exc).startswith(_ANMELDUNG_ABGELEHNT):
            return "anmeldung", None
        return "rscp_passwort", None
    except (OSError, ValueError):
        return "rscp_passwort", None
    return "ok", verbindung


def _e3dc_live_laden():
    """Lädt die Lesefunktionen des Livedienstes, ohne dessen Logdatei anzulegen."""
    vorher = os.environ.get("E3DC_LOG_TO_FILE")
    os.environ["E3DC_LOG_TO_FILE"] = "0"
    try:
        from . import e3dc_live

        return e3dc_live
    except Exception:
        return None
    finally:
        if vorher is None:
            os.environ.pop("E3DC_LOG_TO_FILE", None)
        else:
            os.environ["E3DC_LOG_TO_FILE"] = vorher


def _gueltige_zahl(daten, schluessel, gueltig_schluessel):
    if daten.get(gueltig_schluessel) is not True:
        return None
    wert = daten.get(schluessel)
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
        return None
    return float(wert)


def e3dc_anlage_erkennen(verbindung):
    """Liest Anlagenwerte nur lesend über die Lesefunktionen des Livedienstes.

    Unbekannte, ungültige oder unplausible Werte bleiben None, nie 0. Die Verbindung wird
    danach geschlossen.
    """
    vorschlag = dict.fromkeys(("speichergroesse", "wrleistung", "einspeiselimit", "pv_kwp", "wallbox"))
    live = _e3dc_live_laden()
    daten = {}
    if live is not None:
        for lesen in (
            live.get_system_info,
            lambda c: live.get_ems_config(c, include_house_fuse=False),
            lambda c: live.get_bat(c, None),
            lambda c: live.get_wb(c, {}),
        ):
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    gelesen = lesen(verbindung)
            except Exception:
                # Ein fehlgeschlagener Lesevorgang lässt nur seine Vorschläge leer.
                continue
            if isinstance(gelesen, dict):
                daten.update(gelesen)
    verbindung.close()
    speicher = _gueltige_zahl(daten, "bat_total_usable_kwh", "bat_capacity_valid")
    if speicher is not None and 1.0 <= speicher <= 1000.0:
        vorschlag["speichergroesse"] = round(speicher, 1)
    leistung = _gueltige_zahl(daten, "e3dc_ac_nominal_power_w", "e3dc_ac_nominal_power_valid")
    if leistung is not None and 1000.0 <= leistung <= 100000.0:
        vorschlag["wrleistung"] = int(round(leistung))
    # Werte ab 100 liest der Speicherplaner als Watt; höhere Grenzen bleiben leer, dann gilt der Livewert.
    grenze = _gueltige_zahl(daten, "derate_at_power_w", "derate_at_power_w_valid")
    if grenze is not None and grenze >= 100.0 and round(grenze / 1000.0, 1) < 100.0:
        vorschlag["einspeiselimit"] = round(grenze / 1000.0, 1)
    kwp = _gueltige_zahl(daten, "installed_peak_power_kwp", "installed_peak_power_valid")
    if kwp is not None and 0.5 <= kwp <= 500.0:
        vorschlag["pv_kwp"] = round(kwp, 1)
    if "wb_status_valid" in daten:
        vorschlag["wallbox"] = daten.get("wb_status_valid") is True
    return vorschlag


def _zahl_text(wert):
    return f"{wert:g}".replace(".", ",")


def vorschlaege_bestaetigen(vorschlag):
    """Zeigt die gelesenen Werte und übernimmt sie nur nach Bestätigung; sonst bleiben sie leer."""
    werte = {"speichergroesse": "", "wrleistung": "", "einspeiselimit": "", "forecast1": ""}
    zeilen = (
        ("Speicher (nutzbar)", vorschlag.get("speichergroesse"), "kWh"),
        ("Wechselrichter", vorschlag.get("wrleistung"), "W"),
        ("Einspeisegrenze", vorschlag.get("einspeiselimit"), "kW"),
        ("PV-Leistung", vorschlag.get("pv_kwp"), "kWp"),
    )
    print("\n--- VOM E3DC GELESEN ---\n")
    for name, wert, einheit in zeilen:
        text = f"{_zahl_text(wert)} {einheit}" if wert is not None else "nicht gelesen, später im Browser eintragen"
        print(f"  {name + ':':<22}{text}")
    if vorschlag.get("pv_kwp") is not None:
        print("  Dachneigung und Ausrichtung kennt der E3DC nicht; sie lassen sich im Browser anpassen.")
    wallbox = vorschlag.get("wallbox")
    if wallbox is True:
        wallbox_text = "gemeldet, Einrichtung im Browser (Einfache Ansicht › Wallbox)"
    else:
        wallbox_text = "keine gemeldet" if wallbox is False else "nicht gelesen"
    print(f"  {'E3DC-Wallbox:':<22}{wallbox_text}")
    if all(wert is None for _name, wert, _einheit in zeilen):
        return werte
    if str(ask("\nDiese Werte übernehmen? (j/n)", "j", False) or "").strip().lower() != "j":
        print("→ Nicht übernommen; die Werte lassen sich im Browser eintragen.")
        return werte
    for schluessel in ("speichergroesse", "wrleistung", "einspeiselimit"):
        if vorschlag.get(schluessel) is not None:
            werte[schluessel] = f"{vorschlag[schluessel]:g}"
    if vorschlag.get("pv_kwp") is not None:
        werte["forecast1"] = f"35/0/{vorschlag['pv_kwp']:g}"
    return werte


def _verdeckt(prompt, bisher):
    hinweis = " (Enter behält die bisherige Eingabe)" if bisher else ""
    return getpass.getpass(f"{prompt}{hinweis}: ") or bisher


def _pflichtangabe(abfrage, name):
    """Wiederholt die Abfrage, bis sie nicht leer ist; ohne Passwort und RSCP-Passwort startet der Livedienst nicht."""
    while True:
        wert = abfrage()
        if str(wert or "").strip():
            return wert
        print(f"✗ {name} ist Pflicht: Ohne diese Angabe meldet sich E3DC-Control nicht am E3DC an.")


# Fester RSCP-Port des E3DC; ein abweichender lässt sich im Config-Editor eintragen.
_RSCP_PORT = "5033"


def verbindung_und_anlage_abfragen():
    """Fragt die Verbindung zum E3DC ab, prüft sie sofort und schlägt Anlagenwerte vor.

    Anlagenwerte stehen nur nach Bestätigung in der Konfiguration; ohne Bestätigung, ohne
    Verbindung oder bei unbekannten Werten bleiben sie leer.
    """
    werte = {
        "server_ip": "", "server_port": _RSCP_PORT, "user": "", "password": "", "aes": "",
        "speichergroesse": "", "wrleistung": "", "einspeiselimit": "", "forecast1": "",
    }
    print("\n--- VERBINDUNG ZUM E3DC ---\n")
    print("Benötigt werden IP-Adresse, Benutzer mit Passwort und RSCP-Passwort des E3DC.")
    print(_RSCP_PASSWORT_WEG)
    print(_BENUTZER_WEG)
    print("Ohne IP-Adresse geht es ohne Verbindung weiter; alles lässt sich später im Browser eintragen.\n")
    fragen = ("adresse", "benutzer", "rscp")
    while True:
        if "adresse" in fragen:
            werte["server_ip"] = str(ask("IP-Adresse des E3DC", werte["server_ip"], False) or "").strip()
            if not werte["server_ip"]:
                print("→ Ohne IP-Adresse: Verbindung später im Browser eintragen.")
                return werte
        if "benutzer" in fragen:
            # Enter übernimmt den Vorschlag bzw. die vorige Eingabe; leer bleibt der Benutzer nie.
            werte["user"] = str(ask("E3DC-Benutzer", werte["user"] or _BENUTZER_VORSCHLAG, False) or "").strip()
            werte["password"] = _pflichtangabe(
                lambda: _verdeckt("Passwort des E3DC-Benutzers", werte["password"]),
                "Das Passwort des E3DC-Benutzers",
            )
        if "rscp" in fragen:
            werte["aes"] = _pflichtangabe(
                lambda: _verdeckt("RSCP-Passwort (AES-Passwort)", werte["aes"]),
                "Das RSCP-Passwort",
            )
        print("\n→ Verbindung zum E3DC wird geprüft …")
        ergebnis, verbindung = e3dc_verbindung_pruefen(
            werte["server_ip"], werte["server_port"], werte["user"], werte["password"], werte["aes"],
        )
        if ergebnis == "ok":
            print("✓ Verbindung und Anmeldung in Ordnung.")
            werte.update(vorschlaege_bestaetigen(e3dc_anlage_erkennen(verbindung)))
            return werte
        print(_VERBINDUNG_MELDUNG[ergebnis])
        if str(ask("Eingabe korrigieren? (j/n)", "j", False) or "").strip().lower() != "j":
            print("→ Die Angaben werden ungeprüft übernommen und lassen sich im Browser ändern.")
            return werte
        fragen = _VERBINDUNG_NACHFRAGE[ergebnis]


def speicherregelung_abfragen():
    """Letzte Frage der Neuinstallation vor dem Start der Dienste; Vorschlag J, nur „n“ schaltet aus."""
    print("\n--- SPEICHERREGELUNG ---\n")
    print("Eingeschaltet regelt E3DC-Control den Speicher gleich nach dem Start der Dienste.")
    print("Ausgeschaltet beobachtet E3DC-Control nur und sendet dem Speicher nichts; einschalten lässt sie sich")
    print(f"jederzeit {_SPEICHERREGELUNG_WEG}.")
    antwort = str(input(_SPEICHERREGELUNG_FRAGE) or "").strip().lower()
    return not antwort.startswith("n")


def _in_web_konfiguration(cfg, speicherregelung=None):
    """Überträgt Verbindung und Startwert der Speicherregelung in die Web-Konfiguration einer neuen Installation.

    Die Web-Konfiguration entsteht schon beim Einrichten des Webportals mit leeren
    Verbindungsfeldern; der spätere Import aus e3dc.config.txt füllt nur fehlende Schlüssel
    und übernimmt die Verbindung deshalb nicht. Steht dort schon eine Verbindung (bestehende
    Installation), bleibt die Web-Konfiguration unverändert. Die Speicherregelung wird nur bei
    „n“ geschrieben; ohne Schlüssel bleibt sie wie bisher eingeschaltet.
    """
    aenderung = {}
    if str(cfg.get("server_ip") or "").strip():
        aenderung.update({
            "server_ip": cfg["server_ip"],
            "server_port": cfg["server_port"],
            "e3dc_user": cfg["user"],
            "e3dc_password": cfg["password"],
            "aes_password": cfg["aes"],
        })
    if speicherregelung is False:
        # Wie der Schalter im Config-Editor: Wert und Zeitpunkt in einer Speicherung.
        aenderung.update({
            "storage_regulation_enabled": 0,
            "storage_regulation_changed_ts": f"{time.time():.6f}",
        })
    if not aenderung:
        return None
    from . import config_manager

    daten = config_manager._load_v4()
    if isinstance(daten, dict) and daten:
        if str(daten.get("server_ip") or "").strip():
            print("ℹ️  Die Web-Konfiguration enthält bereits eine E3DC-Verbindung; sie bleibt unverändert.")
            return False
        daten.update(aenderung)
        if config_manager._save_v4(config_manager._sort_by_blocks(daten)) is True:
            if "server_ip" in aenderung:
                print("✓ Verbindung zum E3DC in die Web-Konfiguration übernommen.")
            if speicherregelung is False:
                print(f"✓ Die Speicherregelung bleibt nach dem Start aus; einschalten {_SPEICHERREGELUNG_WEG}.")
            return True
    print("⚠ Die Angaben konnten nicht in die Web-Konfiguration übernommen werden; bitte im Browser prüfen.")
    log_warning("create_config", "Angaben konnten nicht in die Web-Konfiguration übernommen werden")
    return False


def create_e3dc_config(headless=False, *, install_path=None, install_user=None, datei_schon_angeboten=False):
    """Grundkonfiguration: Verbindung prüfen, Anlagenwerte vorschlagen, übrige Werte mit Vorgaben."""
    print("\n=== E3DC-Konfiguration erstellen ===\n")
    config_logger.info("Starte Konfigurations-Wizard.")

    try:
        authority = _resolve_config_authority(
            install_path=install_path,
            install_user=install_user,
        )
    except Exception as exc:
        print(f"✗ Konfigurationskontext ist nicht vertrauenswürdig: {exc}")
        log_error("create_config", "Konfigurationskontext konnte nicht gebunden werden", exc)
        return False

    # Nur fragen, wenn eine Datei da ist und die Installation sie nicht schon angeboten hat.
    vorhandene = os.path.join(str(authority.get("home_dir") or ""), "Install", "e3dc.config.txt")
    copy_existing = "n"
    if not datei_schon_angeboten and os.path.isabs(vorhandene) and os.path.isfile(vorhandene):
        copy_existing = ask("Vorhandene e3dc.config.txt übernehmen? (j/n)", "n", headless)

    if copy_existing and copy_existing.lower() == "j":
        if copy_existing_config(
            install_path=authority["install_path"],
            install_user=authority["install_user"],
        ):
            return True
        else:
            print("\nFortfahren mit neuer Konfiguration...\n")
            config_logger.warning("Kopieren der Konfiguration fehlgeschlagen, fahre mit neuer Konfiguration fort.")

    # Alle Werte außer der Verbindung und den bestätigten Anlagenwerten folgen den Vorgaben;
    # eingestellt werden sie im Browser (Zahnrad › Einfache Ansicht).
    cfg = _standard_konfiguration()
    speicherregelung = None
    if not headless:
        cfg.update(verbindung_und_anlage_abfragen())
        speicherregelung = speicherregelung_abfragen()

    if write_e3dc_config(
        cfg,
        install_path=authority["install_path"],
        install_user=authority["install_user"],
    ) is not True:
        return False
    print(f"\n✓ Konfiguration gespeichert unter {authority['config_path']}\n")
    if not headless:
        _in_web_konfiguration(cfg, speicherregelung)
    log_task_completed("Konfiguration erstellen", details="Manuell über Wizard erstellt")
    return True


def write_e3dc_config(cfg, *, install_path=None, install_user=None):
    """Rendert im Speicher und projiziert die Konfiguration transaktional."""

    try:
        authority = _resolve_config_authority(
            install_path=install_path,
            install_user=install_user,
        )
        with io.StringIO() as f:
            # Grunddaten
            write_param(f, "server_ip", cfg["server_ip"])
            write_param(f, "server_port", cfg["server_port"])
            write_param(f, "e3dc_user", cfg["user"])
            write_param(f, "e3dc_password", cfg["password"])
            write_param(f, "aes_password", cfg["aes"])

            f.write("\n# Leistungs- und Speicherparameter\n")
            write_param(f, "wrleistung", cfg["wrleistung"])
            write_param(f, "speichergroesse", cfg["speichergroesse"])
            write_param(f, "speicherEV", cfg["speicherEV"])
            write_param(f, "speicherETA", cfg["speicherETA"])
            write_param(f, "einspeiselimit", cfg["einspeiselimit"])
            write_param(f, "unload", cfg["unload"])
            write_param(f, "ladeschwelle", cfg["ladeschwelle"])
            write_param(f, "ladeende", cfg["ladeende"])
            write_param(f, "ladeende2", cfg["ladeende2"])
            write_param(f, "Ladeende2rampe", cfg["Ladeende2rampe"])
            write_param(f, "maximumLadeleistung", cfg["maximumLadeleistung"])
            write_param(f, "powerfaktor", cfg["powerfaktor"])
            write_param(f, "rb", cfg["rb"])
            write_param(f, "re", cfg["re"])
            write_param(f, "le", cfg["le"])

            is_wb_configured = False
            try:
                is_wb_configured = int(cfg.get("wallbox", -1)) >= 0
            except (ValueError, TypeError):
                pass

            # Wallbox
            f.write("\n# Wallbox Parameter\n")
            write_param(f, "wallbox", cfg["wallbox"])
            write_param(f, "wbmode", cfg.get("wbmode", ""), is_wb_configured)
            write_param(f, "wbminlade", cfg.get("wbminlade", ""), is_wb_configured)
            write_param(f, "wbminSoC", cfg.get("wbminSoC", ""), is_wb_configured)
            write_param(f, "wbmaxladestrom", cfg.get("wbmaxladestrom", ""), is_wb_configured)
            write_param(f, "wbminladestrom", cfg.get("wbminladestrom", ""), is_wb_configured)
            write_param(f, "wbhour", cfg.get("wbhour", ""), is_wb_configured)
            write_param(f, "Wbvon", cfg.get("Wbvon", ""), is_wb_configured)
            write_param(f, "Wbbis", cfg.get("Wbbis", ""), is_wb_configured)

            # Wärmepumpe
            f.write("\n# Wärmepumpe Parameter\n")
            write_param(f, "WP", str(cfg["WP"]).lower())
            write_param(f, "shellyem_ip", cfg.get("shellyem_ip", ""), cfg["WP"])
            write_param(f, "WPHeizlast", cfg.get("WPHeizlast", ""), cfg["WP"])
            write_param(f, "WPHeizgrenze", cfg.get("WPHeizgrenze", ""), cfg["WP"])
            write_param(f, "WPLeistung", cfg.get("WPLeistung", ""), cfg["WP"])
            write_param(f, "WPMin", cfg.get("WPMin", ""), cfg["WP"])
            write_param(f, "WPMax", cfg.get("WPMax", ""), cfg["WP"])

            write_param(f, "heizstab", cfg.get("heizstab", "0"))
            write_param(
                f,
                "heizstab_ip",
                cfg.get("heizstab_ip", ""),
                cfg.get("heizstab", "0") == "1",
            )

            # Direktvermarktung
            f.write("\n# Direktvermarktung\n")
            write_param(f, "dv", cfg.get("dv", "0"))
            write_param(
                f,
                "dvwbkwh",
                cfg.get("dvwbkwh", "30"),
                cfg.get("dv", "0") == "1",
            )
            write_param(
                f,
                "dvmp",
                cfg.get("dvmp", "60"),
                cfg.get("dv", "0") == "1",
            )

            # Awattar
            f.write("\n# Awattar Parameter\n")
            write_param(f, "awattar", str(cfg["awattar"]).lower())
            write_param(f, "awmwst", cfg.get("awmwst", ""), cfg["awattar"])
            write_param(f, "awnebenkosten", cfg.get("awnebenkosten", ""), cfg["awattar"])
            write_param(f, "awaufschlag", cfg.get("awaufschlag", ""), cfg["awattar"])
            write_param(f, "awland", cfg.get("awland", ""), cfg["awattar"])

            # Telegram
            f.write("\n# Telegram Benachrichtigungen\n")
            write_param(f, "telegram_token", cfg.get("telegram_token", ""))
            write_param(f, "telegram_chat_id", cfg.get("telegram_chat_id", ""))
            write_param(
                f,
                "telegram_stats_enable",
                cfg.get("telegram_stats_enable", "0"),
            )
            write_param(
                f,
                "telegram_weekly_enable",
                cfg.get("telegram_weekly_enable", "1"),
            )

            # OpenMeteo + Forecast
            f.write("\n# OpenMeteo & Forecast Parameter\n")
            write_param(f, "openmeteo", str(cfg["openmeteo"]).lower())
            write_param(f, "hoehe", cfg.get("hoehe", ""), cfg["openmeteo"])
            write_param(f, "laenge", cfg.get("laenge", ""), cfg["openmeteo"])
            write_param(f, "forecast1", cfg.get("forecast1", ""), cfg["openmeteo"])
            write_param(
                f,
                "forecast2",
                cfg.get("forecast2", ""),
                cfg.get("forecast2_enabled", False),
            )
            write_param(
                f,
                "forecast3",
                cfg.get("forecast3", ""),
                cfg.get("forecast3_enabled", False),
            )
            write_param(f, "ForecastSoc", cfg.get("ForecastSoc", ""), cfg["openmeteo"])
            write_param(
                f,
                "ForecastConsumption",
                cfg.get("ForecastConsumption", ""),
                cfg["openmeteo"],
            )
            write_param(
                f,
                "ForecastReserve",
                cfg.get("ForecastReserve", ""),
                cfg["openmeteo"],
            )
            payload = f.getvalue().encode("utf-8")

        _project_config_payload(payload, authority)
        config_logger.info(
            "Konfigurationsdatei sicher geschrieben: %s",
            authority["config_path"],
        )
        return True
    except Exception as e:
        print(f"✗ Fehler beim Schreiben der Konfiguration: {e}")
        log_error(
            "create_config",
            f"Fehler beim Schreiben der Konfigurationsdatei: {e}",
            e,
        )
        return False


register_command("7", "E3DC-Konfiguration erstellen", create_e3dc_config, sort_order=70)
