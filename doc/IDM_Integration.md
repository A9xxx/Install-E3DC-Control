# iDM-Wärmepumpen-Integration für E3DC-Control

Dieses Modul ermöglicht die Anbindung von **iDM-Wärmepumpen** (z. B. AERO, TERRA mit Navigator 1.7 oder 2.0 Regler) an das E3DC-Control Web-Portal. Die Kommunikation erfolgt über **Modbus-TCP**.

---

## 1. Funktionen

*   **Live-Monitoring:** Anzeige von Außentemperatur (inkl. Mitteltemperatur), Verdichterfrequenz (Hz), Vorlauf, Rücklauf-Soll, Warmwasser (Soll/Ist), Heizleistung und aktuellem Betriebszustand im Dashboard.
*   **Interaktive native Steuerung:** Volle native Unterstützung für **Modbus-Register 74 (PV-Überschuss)**. E3DC-Control meldet der Wärmepumpe ohne Cloud und MQTT den Anteil des PV-Überschusses, den die Verbraucherverteilung ihr zuweist, begrenzt auf „Max kW“ (Standard 2 kW).
*   **Intelligentes Kühlen (Sommer):** Der Software-Thermostat liest die Kältespeichertemperatur aus Register `1010` und steuert die externe Kühlanforderung über Register `1711` mit Hysterese. Der Smart-Grid-Status in Register `1006` wird ausschließlich gelesen.
*   **COP-Berechnung:** Automatische Berechnung des aktuellen Wirkungsgrades (Arbeitszahl) basierend auf thermischer Leistung und elektrischer Aufnahme.
*   **Historisierung:** Erfassung der Wärmepumpen-Daten in der SQLite-Datenbank für Langzeit-Statistiken inkl. präziser **Tages-Arbeitszahl**.
*   **MQTT-Bridge:** Nahtlose Integration in Smart-Home-Systeme via MQTT Hub.
*   **UI-Übersetzung:** Rohe Betriebszustände der iDM (1, 2, 3 ...) werden im Dashboard automatisch in verständliche Betriebsarten (Heizen, Kühlen, Warmwasser, Abtauen) übersetzt.

---

## 2. Voraussetzungen

1.  **Gebäudeleittechnik (GLT):** Die Modbus-TCP Schnittstelle muss in der Navigator-Regelung unter dem Menüpunkt „Gebäudeleittechnik“ freigeschaltet sein (erfordert ggf. den Fachmann-Code).
2.  **Netzwerk:** Die Wärmepumpe muss im selben LAN wie der Raspberry Pi erreichbar sein.
3.  **Port 502:** Der Standard-Modbus-Port 502 muss offen sein.

---

## 3. Installation

Die Einrichtung erfolgt über Web-Config und Installationszentrale:

1. Öffne den **Config Editor**.
2. Aktiviere unter **Peripherie › Verbraucher › Wärmepumpe** (früher „Smart Home & Verbrauchsprognose“) **WP-/Verbrauchslogging** und wähle als Wärmepumpen-Typ **iDM**.
3. Trage die lokale iDM-IP ein und speichere die Konfiguration.
4. Öffne die **Installationszentrale** und installiere beziehungsweise starte
   `e3dc-idm-live` und den gemeinsamen Wärmepumpen-Manager `energy_manager`.
   Die benötigte Bibliothek `pymodbus` wird dabei vorbereitet.

---

## 4. Konfiguration

Die Einstellungen werden in `data/e3dc_v4.json` gespeichert und bequem über den **Config Editor** im Web-Portal angepasst. Eine alte `e3dc.config.txt` wird nur noch bei der Migration als Fallback gelesen:

| Parameter | Beschreibung |
| :--- | :--- |
| `wp_type` | Muss auf `1` stehen (iDM Modbus). |
| `idm_ip` | Die lokale IP-Adresse deiner iDM-Wärmepumpe. |
| `khl` | Kühlung Soll in Grad C. Wird als Software-Grenze genutzt, nicht zyklisch als EEPROM-Temperatur geschrieben. |

Die Überschussvorgabe an Register 74 steht im Block „iDM PV-Grundlast via Register 74“: „Reg. 74 aktiv“
(Standard Ja), „Max kW“ (Standard 2,0), „Min kW“ (Standard 0,8; darunter meldet E3DC-Control 0 kW) und
„Rampe kW/Zyklus“.

---

## 5. Technik & Datenfluss

### Der Live-Dienst (`idm_live.py`)
Dieser Dienst fungiert als Modbus-Client und fragt die IDM etwa alle **15 Sekunden** ab.
*   **Word-Swap:** Da iDM die Daten im Big-Endian-Format mit vertauschten Words (CD AB) sendet, führt das Skript automatisch ein Word-Swapping durch, um korrekte IEEE-754-Float-Werte zu erhalten.
*   **Daten-Übergabe:** Die Werte werden in `/var/www/html/ramdisk/waermepumpe.json` geschrieben.

### Die native Überschusssteuerung (`energy_manager.py`)
Ab Version 3.8.8.1 wurde die veraltete und unsichere "IDM MQTT Bridge" komplett beerdigt. Die Steuerung erfolgt jetzt nativ und blitzschnell direkt aus dem Kern des E3DC-Control Smart-Homes:
*   **Register 74 (Überschuss):** E3DC-Control schreibt die der Wärmepumpe zugewiesene Leistung als positiven Wert in kW (z. B. `1.5`). Unter „Min kW“ steht dort 0, nach oben gilt „Max kW“. Steigende Werte folgen der Rampe mit mindestens 10 Sekunden Abstand.
*   **Kühlanforderung (Register 1711):** Im Sommerbetrieb bewertet der Software-Thermostat die aus Register `1010` gelesene Kältespeichertemperatur und schreibt die bestätigte externe Kühlanforderung als `0` oder `1` auf Register `1711`. Register `1006` wird nicht gesetzt.


### Ruhige PV-Grundlast mit Leistungsobergrenze

Für Anlagen mit starker PV kann die IDM morgens bei ausreichendem Überschuss als ruhige Grundlast laufen. E3DC-Control sendet dabei keine zyklischen Temperatur-Sollwerte, sondern Leistungs-/Überschusswerte und externe Anforderungen über Modbus. Eine konfigurierbare Obergrenze begrenzt die Leistungsanforderung, z.B. auf 2 kW, damit die WP nicht nervös zwischen Aus und Vollgas pendelt.

Die Schutzlogik besteht aus:

- Mindestlaufzeit und Nachlaufzeit gegen Takten,
- Hysterese an den Temperaturgrenzen,
- Keep-alive nur für aktive externe Anforderungen,
- keine zyklischen Schreibzugriffe auf EEPROM-relevante Temperaturparameter.
---

## 6. Boost-Steuerung & Software-Thermostat

> **Wichtiger Architektur-Hinweis:** Die iDM verhält sich anders als die Luxtronik!

### Das Problem: Externe Register überschreiben den internen Setpoint

Wenn in den iDM-Modbus-Registern eine externe Anforderung gesetzt wird, **ignoriert die iDM ihren intern konfigurierten Temperatur-Setpoint** und heizt/kühlt ohne eigene Begrenzung:

| Register | Funktion | Wert `1` = |
| :--- | :--- | :--- |
| `1710` | Externe Heizanforderung | iDM heizt, ignoriert internen HZ-Setpoint |
| `1711` | Externe Kühlanforderung | iDM kühlt, ignoriert internen KHL-Setpoint |
| `1712` | Externe WW-Anforderung | iDM heizt WW, ignoriert internen WW-Setpoint |

Register `1006` ist ein read-only Smart-Grid-Status. Der manuelle Scanner liest ihn genau einmal als Input-Register per FC04; die Werte `0`, `1` und `2` sind ausschließlich Diagnosewerte und werden von E3DC-Control nicht geschrieben.

Die in `e3dc_v4.json` konfigurierten Grenzwerte (`wws`, `www`, `hz`, `khl`) kennt die iDM **nicht** als eigene interne Sollwerte. E3DC-Control nutzt sie als Software-Thermostat mit Hysterese und Nachlaufzeit.

### Beginn und Ende der Anforderungen

E3DC-Control liest die Ist-Temperaturen aus dem iDM-Modbus und schaltet jede externe Anforderung mit Hysterese. Das gilt für die PV-Überschuss-Automatik und für den manuellen Boost im Dashboard gleichermaßen:

| Anforderung | Ist-Temperatur aus Register | Beginn | Ende |
| :--- | :--- | :--- | :--- |
| Warmwasser (`1712`) | `1014`, ohne Messwert `1030` | Ist < Soll − 8 °C | Ist ≥ Soll |
| Heizung (`1710`) | `1008` | Ist < Soll − 2 °C | Ist ≥ Soll |
| Kühlung (`1711`) | `1010` | Ist > Soll + 2 °C | Ist ≤ Soll |

Zwischen Beginn und Ende bleibt der bisherige Zustand bestehen. Fehlt die Ist-Temperatur, stellt E3DC-Control keine Anforderung.

```
Beispiel: www = 48 °C
→ Warmwasser-Ist 45 °C: kein neuer Beginn, eine laufende Anforderung läuft weiter
→ Warmwasser-Ist 39 °C: Register 1712 geht auf 1
→ Warmwasser-Ist 48 °C: Register 1712 geht auf 0
```

### Sommer- vs. Winter-Modus

Der Modus wird anhand der **mittleren Außentemperatur der iDM** (Register 1002, Datei `waermepumpe.json`) bestimmt und mit dem konfigurierten `heizgrenze_temp`-Wert verglichen:

| Bedingung | Modus | Aktive Register |
| :--- | :--- | :--- |
| Mitteltemp > Heizgrenze | **Sommer** | WW (`1712`); Kühlung (`1711`) zusätzlich erst ab der „iDM Kühlgrenze“ (Standard 23 °C) |
| Mitteltemp <= Heizgrenze | **Winter** | Heizung (`1710`) + WW (`1712`) |

> **Ersatzwert:** Fehlt die mittlere Außentemperatur, verwendet E3DC-Control die aktuelle Außentemperatur; fehlt auch diese, rechnet es mit 20 °C. Bei der voreingestellten Heizgrenze gilt dann der Sommer-Modus ohne Heizanforderung; auch die Kühlung bleibt aus, weil die Standard-Kühlgrenze von 23 °C nicht erreicht ist.

---

## 7. Troubleshooting

### Keine Daten im Dashboard?
1. Prüfe, ob der Dienst läuft:
   ```bash
   sudo systemctl status e3dc-idm-live
   ```
2. Prüfe auf Modbus-Fehler im Log:
   ```bash
   journalctl -u e3dc-idm-live -n 50
   ```
3. Teste die Erreichbarkeit der IDM:
   ```bash
   ping <DEINE_IDM_IP>
   ```

### Falsche Werte?
Stelle sicher, dass in der IDM-Regelung Modbus TCP aktiviert ist und die Liste der Standard-Register (Navigator 2.0) verwendet wird.

### Automatik ausschalten

E3DC-Control beendet den Auftrag sofort. Ein belegter laufender Verdichter behält
seine allgemeine Mindestlaufzeit, auch nach einem Pre-Dump-Auftrag. Die Restfrist
kann durch eine Verringerung der Mindestlaufzeit kürzer werden. Eine Erhöhung,
ein erneutes Aus oder ein Dienstneustart verlängert sie nicht.

Danach nimmt E3DC-Control ausschließlich seinen eigenen bestätigten positiven
PV-Überschusswert in Register 74 über den vorhandenen Schreibweg auf 0 kW zurück.
Die bestehende Schreibquittierung bleibt maßgeblich. Bei unbestätigtem Schreiben
zeigt der Export `null` mit dem Grund `write_unconfirmed`.

Je Ausgang erfolgen höchstens drei Rücknahmeversuche mit mindestens 60 Sekunden
Abstand. Bleibt die Rücknahme unbestätigt oder ist sie 900 Sekunden nicht
ausführbar, erscheint einmal eine Warnung. Für die flüchtige PV-Vorgabe in Register 74
folgt anschließend höchstens alle 15 Minuten ein leiser weiterer Versuch, bis die
Rücknahme bestätigt ist oder eine neue eigene Freigabe die Episode ersetzt.
Beim administrativen Dienstende gibt E3DC-Control keine Gerätebefehle aus,
auch nicht auf Register 74 oder 1710–1712. Ein Dienstende ist kein Nutzer-Aus.

### Dienstneustart bei laufendem Auftrag

Startet der Dienst neu, während ein eigener Auftrag läuft, liest E3DC-Control die
Anforderungsregister 1710–1712 zurück und führt den Auftrag ohne erneutes Schreiben
weiter. Laufzeit und Mindestlaufzeit zählen ab dem ursprünglichen Beginn. Endet der
Grund des Auftrags, nimmt E3DC-Control die Anforderung wie ohne Neustart einmal
zurück. Das gilt bis zu 20 Minuten Stillstand des Dienstes; danach übernimmt
E3DC-Control den alten Auftrag nicht mehr. Eine Anforderung ohne eigenen Auftrag
bleibt unberührt.
