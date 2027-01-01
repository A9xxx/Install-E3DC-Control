# E3DC-Control v5.6.8a

E3DC-Control 5.6.8a ist ein Korrekturupdate zu 5.6.8. Es behebt, dass Wallboxen nicht aus PV-Überschuss luden, wenn „Speicherregelung aktiv“ ausgeschaltet ist. Außerdem hält bei der experimentellen Speicherregelung eine kurze Messlücke die Ladung nicht mehr unnötig lange auf. Für alle anderen Anlagen ändert sich nichts.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Nur bei ausgeschalteter Speicherregelung:** Ein angestecktes Auto kann nach dem Update bei genug PV-Überschuss von selbst zu laden beginnen. Auch ein Heizstab, eine iDM-Wärmepumpe oder eine Wärmepumpe über SG Ready kann wieder mit PV-Überschuss laufen, wenn das eingerichtet ist.

## Korrekturen

- **Wallbox:** Bei ausgeschalteter Speicherregelung galt das Ladebudget dauerhaft als ungültig. Eine laufende Ladung endete nach einer Minute, eine neue begann nicht, und die Anzeige meldete „Angehalten: Messwerte fehlen“. Jetzt lädt das Auto wieder nach gemessenem PV-Überschuss.
- **Wärmepumpe und Heizstab:** Auch Heizstab, iDM-Wärmepumpen und Wärmepumpen über SG Ready bekommen bei ausgeschalteter Speicherregelung wieder PV-Überschuss zugeteilt. Für Luxtronik-Wärmepumpen gilt das noch nicht.
- **Experimentelle Speicherregelung:** Fehlt der Wallbox-Messwert nur kurz, gilt das Ladebudget wieder, sobald die Messung da ist. Bisher blieb es bis zu 30 Sekunden ungültig; zwei solche Lücken hintereinander konnten die Ladung beenden.

## Bekannte Grenzen

- **Luxtronik-Wärmepumpe bei ausgeschalteter Speicherregelung:** Sie wird weiterhin nicht aus PV-Überschuss angehoben. Die normale Heizung läuft davon unabhängig.
- **Wallbox mit automatischer Phasenumschaltung (zum Beispiel openWB Pro) bei ausgeschalteter Speicherregelung:** Reicht die Sonne bei dreiphasiger Ladung nur noch für eine Phase, schaltet die Box nicht um, sondern stoppt, und die Ladung kann danach stehen bleiben. Abhilfe: „Speicherregelung aktiv“ einschalten.
- **Experimentelle Speicherregelung mit „Hausreserve (%)“ 0:** Wallbox, Wärmepumpe und Heizstab bekommen keinen Strom aus dem Akku, auch wenn er voll ist. Abhilfe: einen Wert über 0 eintragen.
- **Experimentelle Speicherregelung mit Vorentladen:** Starten die Dienste neu, während der Speicher vorentladen wird und das Auto lädt, kann die Ladung einmal für etwa 30 Sekunden auf 6 A sinken.
- Bei ausgeschalteter Speicherregelung entscheidet der E3DC selbst über den Akku. Solange er die Sonne vollständig in den Akku lädt, bleibt kein PV-Überschuss für das Auto übrig, und die Ladung beginnt erst danach.
- Bei ausgeschalteter Speicherregelung stützt der Akku das Laden nicht auf Anforderung von E3DC-Control. Sinkt der PV-Überschuss, kann der E3DC trotzdem aus dem Akku nachliefern, bis die Wallbox nach ihrer Wartezeit stoppt.
- Die in den Release Notes zu 5.6.8 genannten Grenzen gelten weiter.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.8a ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.8 nutzen und den Container neu erstellen.

---

# E3DC-Control v5.6.8

E3DC-Control 5.6.8 ist ein Funktions- und Korrekturupdate zu 5.6.7. Schwerpunkte sind eine experimentelle Automatik für Toshiba-Klimaanlagen, neue Matter-Signale, Ubuntu 26.04 und das Zusammenspiel von Auto, Wärmepumpe und Heizstab.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Ubuntu 26.04:** Scheitern Update oder Dienststeuerung über die Weboberfläche, dieses Update einmal über die Konsole ausführen (Rettungsweg in der [Update-Anleitung](doc/Update.md)). Danach funktioniert die Weboberfläche wieder. Die Regelung läuft auch vorher.
- **Matter: Automationen neu anlegen.** Die drei bisherigen Steckdosen entfallen, an ihre Stelle treten fünf Kontaktsensoren. Eine neue Kopplung ist nicht nötig. Fehlen die Sensoren in der App, zuerst App und Steuerzentrale neu starten.
- **Wärmepumpe:** Bei niedrigem Akkustand endet ein manueller Boost, ein laufender Verdichter behält aber bei jeder Wärmepumpe seine Mindestlaufzeit. Der Akku gibt dadurch in diesem Fall etwas mehr Energie ab.
- **Wallbox, „Akku bis Abfahrt“:** In dieser Betriebsart gibt es keinen Netz-Ladeplan mehr. Wer Netzstunden planen möchte, wählt „Sofort bis Preislimit“.
- **Automatisches Update:** Ist es auf Bare Metal eingeschaltet, wirkt es jetzt auch ohne Wärmepumpe. Der Hinweis auf neue Versionen kommt auch in Docker und ohne Wärmepumpe.
- **Strompreis prüfen:** Die Stromsteuer sinkt ab 1. Januar 2027 um 1,95 ct/kWh, mit Mehrwertsteuer um 2,32 ct/kWh, vorerst bis Ende 2027. Eigene Festpreise, Zeitstufen und die Nebenkosten zum Börsenpreis im Config-Editor an das neue Preisblatt des Anbieters anpassen. Bei Tibber kommt der Endpreis automatisch.
- **Klimaanlage:** Die alten Felder für Zeitprofil und Temperaturen im Config-Editor entfallen; sie haben nie etwas geschaltet. Ein Update schaltet die neue Klimasteuerung nicht ein.

## Neu

- **Klimasteuerung für Toshiba (experimentell, ab Werk aus):** Heizt oder kühlt mit eigenem Strom, auf Wunsch auch im günstigen Fenster von Octopus Heat. Mit „Nur anzeigen“ lässt sich vorab ansehen, was die Automatik tun würde. Geschaltet wird nur mit „Steuern“ und nur bei Innengeräten, die auf der Klima-Seite auf „Automatik“ stehen.
- **Matter:** Fünf Signale für Automationen: „Überschuss vorhanden“, „Strom günstig“, „Hausakku voll“, „Auto lädt“ und „Sonne liefert“. Sie wechseln erst, wenn der neue Zustand fünf Minuten anhält. Zum Koppeln gibt es wieder einen QR-Code, erzeugt auf dem eigenen Gerät.
- **OVUM-Wärmepumpe (experimentell):** Ein Shelly Pro 3EM kann den Gesamtverbrauch samt Heizstab messen.
- **Klimaanlage von Hand bedienen:** Ein Klick auf den Namen eines Innengeräts öffnet Ein und Aus, Temperatur, Heizen oder Kühlen, Lüfter und Laufzeit.
- **Einfachere Einrichtung:** Weniger Fragen bei der Installation, und Felder erscheinen erst, wenn das Gerät dazu gewählt ist. Neun Einstellungen ohne Wirkung sind aus dem Config-Editor verschwunden; gespeicherte Werte bleiben erhalten.
- **Klartext an der Wallbox:** Startseite und Wallbox-Seite sagen in einem Satz, warum das Auto lädt oder nicht, und wenn nötig, was zu tun ist.
- **Uhrzeiten im Config-Editor:** Warmwasser, Zirkulation und Ladekurve zeigen Uhrzeiten jetzt als 05:30 statt 5,5. Vorhandene Einstellungen bleiben unverändert.
- **Negative Börsenpreise:** Entfällt die Vergütung erst ab dem nächsten 1. Januar, nennt der Hinweis bei der Einstellung jetzt diesen Tag.

## Korrekturen

- **openWB, Ladestand:** Nach einem Fahrzeugwechsel zeigt die Anzeige nicht mehr den Ladestand des vorigen Autos.
- **openWB Pro und E3DC-Wallbox:** Meldet die Fahrzeug-Cloud beim Anstecken genau 0 %, wird der Ladestand einmal neu abgefragt und das Auto damit geweckt. Eine falsche 0 % während des Ladens wirft das Ladeziel nicht mehr um.
- **E3DC-Wallbox, älterer Eintrag „E3/DC“:** Lädt im günstigen Netzfenster und im Ladeplan jetzt auch ohne Sonne aus dem Netz. Umstellen ist nicht nötig.
- **E3DC-Wallbox, Ladeziel:** Der Ladestand aus der Fahrzeug-Cloud rechnet beim Laden mit der geladenen Energie weiter, höchstens 20 Prozentpunkte. Das Ziel gilt damit auch, wenn das Auto erst nach dem Anstecken ausgewählt wird.
- **Klima-Prognose:** Der geschätzte Verbrauch folgt der gemessenen Leistung bei ähnlicher Außentemperatur, jetzt auch beim Heizen.
- **Wallbox:** Das Ladefenster 00:00 bis 23:59 gilt wie „Kein Zeitfenster“, die Autoauswahl der einfachen Ansicht wird sofort gespeichert, und die go-e stoppt beim Ladeziel in kWh.
- **Benachrichtigungen:** „System gestartet“ und „Netz ist zurück“ kommen zuverlässig.
- **MQTT und Home Assistant:** Die Wallboxleistung kommt nach einem Neustart des Brokers wieder an, und „Wallbox lädt“ geht wieder aus.
- **Diagnosepaket:** Es enthält auf Bare Metal die aktuellen Protokolle aller Dienste.
- **Rückfall auf eine Sicherung:** Er scheitert nicht mehr an ausgeschalteten Zusatzdiensten.
- **Weboberfläche unter Ubuntu 26.04:** Update, Rechte-Reparatur, Modulinstallation und Dienststeuerung sind möglich. Andere Systeme bleiben unverändert.

## Neue Speicherregelung (experimentell, ab Werk aus)

- Lädt das Auto günstig aus dem Netz, lädt der Akku aus übriger Sonne auch oberhalb der Akku-Untergrenze.
- Eine getrennt gemessene Wärmepumpe zählt zum Verbrauch, und „Grundladung stabil“ nutzt bei einer Wolke den Akku statt des Netzes.
- Beim Vorentladen warten Wärmepumpe und Heizstab nicht mehr auf die Wallbox.
- Was ein Auto von seinem Angebot nicht nimmt, steht nach 30 Sekunden dem nächsten Verbraucher zu. Ein volles Auto belegt nichts mehr.
- Ein laufender Heizstab weicht dem Auto oder der Wärmepumpe, wenn sie in der Reihenfolge vor ihm stehen und wirklich Leistung nehmen. Bisher galt die Reihenfolge nur beim Start.

Die vollständige Liste steht im [Changelog](CHANGELOG.md).

## Bekannte Grenzen

- Klimasteuerung: Toshiba weist Anmeldungen und Abfragen zeitweise ab. E3DC-Control versucht es dann meist erst nach einer Stunde wieder; nach einem abgewiesenen Schaltbefehl schaltet es 24 Stunden nichts ein. Ein laufendes Gerät läuft in dieser Zeit weiter, auch bei leerem Akku und im Notstrombetrieb; ausschalten lässt es sich dann nur am Gerät oder in der Toshiba-App.
- Klimasteuerung: Beim ersten Schaltbefehl belegt E3DC-Control einen Geräteplatz im Toshiba-Konto, und die Toshiba-App kann eine neue Anmeldung verlangen. Nur eine Installation je Toshiba-Konto darf auf „Steuern“ stehen. Zeitpläne in der Toshiba-App ausschalten.
- Matter: „Überschuss vorhanden“ ist für kleine Verbraucher bis etwa 300 W gedacht. Größere brauchen den Überschuss selbst auf und schalten dann häufig.
- Neue Speicherregelung: Bei später Abregelung am Nachmittag kann trotz Pre-Dump ein Teil der Abregelung bestehen bleiben.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden. Für Ubuntu 26.04 gilt der Hinweis oben.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.8 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Steht die Klimasteuerung auf „Steuern“, sie zuerst auf „Aus“ stellen und warten, bis die Klima-Seite das Ausschalten nicht mehr als offen zeigt; 5.6.7 kann ein laufendes Gerät nicht ausschalten.

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.7 nutzen und den Container neu erstellen. Einzelheiten stehen in der Rollback-Anleitung.

---

# E3DC-Control v5.6.7

E3DC-Control 5.6.7 ist ein Korrektur- und Aufräumupdate zu 5.6.6. Schwerpunkte sind die Push-Benachrichtigungen, der Wiederanlauf der E3DC-Wallbox und die neue Speicherregelung.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Push-Benachrichtigungen prüfen:** Kommen keine Nachrichten mehr an, das Gerät im Config-Editor bei den Push-Benachrichtigungen einmal mit „Dieses Gerät registrieren“ neu anmelden. Das ist auf jedem betroffenen Handy oder Rechner einmal nötig.
- **Docker mit Bridge-Netzwerk und openWB als Secondary:** Fehlt die Adresse des openWB-Hauptgeräts, bitte einmal neu eintragen. Sie bleibt danach erhalten.
- **Weniger Felder im Config-Editor:** Einstellungen, die keinen Einfluss mehr auf die Regelung hatten, werden nicht mehr angezeigt. Gespeicherte Werte bleiben erhalten; einzustellen ist nichts.

## Korrekturen

- **Push-Benachrichtigungen:** Updates, Neustarts des Docker-Containers und „Rechte reparieren“ löschen die Schlüssel für den Versand nicht mehr. Die Neuanmeldung eines Geräts gelingt auch, wenn der Browser noch die alte Anmeldung gespeichert hat.
- **E3DC-Wallbox:** Bestätigt die Box einen Stopp erst, nachdem das Laden schon wieder freigegeben ist, startet die Ladung danach wieder. Bisher blieb sie bis zum Abstecken aus.
- **Speicher:** Eine Ladegrenze von 0 W wird auch dann gesendet, wenn der E3DC noch eine kleine frühere Grenze zurückmeldet.
- **Anleitungen:** Update sehr alter Anlagen, API, iDM-Wärmepumpe, MQTT und Pre-Dump sind berichtigt.

## Neue Speicherregelung (experimentell, ab Werk aus)

- Der Ladestrom eines Autos folgt nach einer Wolke wieder der Sonne, auch unter dem Mindest-SoC der Wallbox und unter der Ladekurve. Der Speicher lädt dadurch etwas langsamer.
- Speicher ab 25 kWh haben vor Auto, Wärmepumpe und Heizstab nur noch bis zur Tageskurve Vorrang. Was die Verbraucher nicht nehmen, lädt der Speicher weiter bis 80 %.
- Pre-Dump entlädt vor erwarteter Abregelung bei jeder Speichergröße nur so weit, wie Platz fehlt. Notstromreserve und Pre-Dump-Minimum gelten unverändert.

Die vollständige Liste steht im Changelog.

## Bekannte Grenzen

- Neue Speicherregelung: Lädt ein dreiphasiges Auto weniger, als ihm zusteht, startet ein Heizstab oder eine Wärmepumpe, die in der Reihenfolge hinter dem Auto steht, später oder gar nicht.
- Neue Speicherregelung: Bei später Abregelung am Nachmittag kann trotz Pre-Dump ein Teil der Abregelung bestehen bleiben.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.7 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.6 nutzen und den Container neu erstellen. Einzelheiten stehen in der Rollback-Anleitung.

---

# E3DC-Control v5.6.6

E3DC-Control 5.6.6 ist ein Funktions- und Korrekturupdate zu 5.6.5. Schwerpunkte sind das verlässliche Ausschalten der Wallbox, bessere Ladepläne, die Web-PIN bei Zugriff von außen, experimentelle Funktionen für negative Börsenpreise und die neue Speicherregelung.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Ladekurve ohne Zwischenziele:** Stehen beide Zwischenziele auf 0 (Vorgabe) und ist „Prognose auf 100 %“ nicht gewählt, behält die Ladekurve ihren Verlauf über den Tag. Der Speicher lädt dadurch vormittags oft früher als bisher.
- **„Fertig bis“:** Nach der eingestellten Uhrzeit plant E3DC-Control erst wieder, wenn das Auto neu angesteckt wird. Bleibt es stecken, lädt es bei bekanntem Ladestand nur aus Sonne und Akku weiter. Wer das Auto über Nacht stecken lässt und jeden Morgen fertig geladen haben will, steckt es einmal neu an oder nutzt einen täglich wiederholten Ladeplan.
- **Pre-Dump gegen Abregeln:** Der Hausverbrauch bis zum Fensterende zählt jetzt genau einmal. Vor sonnigen Tagen mit Abregelung entlädt der Akku nachts deshalb tiefer als bisher; Pre-Dump-Untergrenze und Notstromreserve gelten unverändert.
- **Web-PIN:** Bei Zugriff von außen verlangt jede Seite mit Anlagendaten die Anmeldung, auch beim Aufruf über localhost oder eine eigene Domain. Beim direkten Aufruf im Heimnetz über die IP-Adresse ändert sich nichts.
- **„Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“ entfällt.** War sie eingeschaltet, gilt die normale Speicher- und Wallbox-Regelung; einzustellen ist nichts.
- **Reserve-Netzladen (experimentell):** Es beginnt erst, wenn mindestens 3 % der Speicherkapazität fehlen, und lässt sich in der Ladeleistung begrenzen.

## Neu

- **Negative Börsenpreise (experimentell, ab Werk aus):** Entfällt die Einspeisevergütung, kann der Speicher Platz für diese Stunden freihalten, bei Bedarf vorher ins Netz entladen, der Heizstab nur dann heizen und das Warmwasser auf das Preisfenster warten. Die Angaben stehen unter „Netz & Tarif › Einspeisevergütung (EEG)“. Die Kostenhistorie zeigt die ausgesetzte Vergütung und den geschätzten Gewinn.
- **OVUM-Wärmepumpe mit MIRA-Regler (experimentell):** nur Anzeige, keine Steuerung.
- **E3DC-Farm (experimentell):** Die einzelnen Geräte hinter einem Farm Controller lassen sich im Energiefluss anzeigen; geregelt wird weiter über den Farm Controller.
- **Eigener Außentemperaturfühler für die Wärmepumpe (experimentell):** Shelly oder MQTT-Wert.
- **Einspeisevergütung:** amtliche Sätze für Inbetriebnahmen bis 31.12.2026 und eine zweite Vergütung für Erweiterungen.

## Korrekturen

- **Wallbox:** Pause, Sperre und Not-Aus gelingen auch bei gleichzeitigem Speichern, fehlenden Preisen und gestörter Ladeplanung. Ladepläne nutzen nach dem Eintreffen neuer Preise auch die Stunden nach Mitternacht. Bei zwei Wallboxen bleibt der Ladeplan der anderen erhalten. Der Mindeststrom bleibt bei Updates erhalten. Auf langsamen Geräten startet das Laden aus Sonne wieder.
- **Wärmepumpe:** Bei Wolken nimmt zuerst das Auto zurück, der PV-Boost der Luxtronik läuft über kurze Wolken weiter, und eine iDM führt ihre Anforderung nach einem Dienstneustart zu Ende.
- **Preise und Planung:** Fehlende SMARD-Tage und gescheiterte Preisabrufe leeren Anzeige und Planung nicht mehr; die Preiskachel zeigt Tiefst- und Höchstpreis richtig.
- **Installer:** längere Wartezeiten bei langsamem Internet, unterbrochene Paketinstallationen werden zu Ende geführt, neue Anlagen beginnen mit „Keine Wallbox“.
- **Rückweg ohne Docker:** Das beim Update angelegte Backup lässt sich wieder über das Hauptmenü einspielen; bisher brach das ab.
- **Neue Speicherregelung (experimentell, ab Werk aus):** ruhigere Starts von Auto, Wärmepumpe und Heizstab, schnellere Erholung nach Wolken, volles Laden, wenn das Tagesziel nicht erreichbar oder die Ladekurve zu Ende ist.

Die vollständige Liste steht im Changelog.

## Bekannte Grenzen

- Die mit „experimentell“ gekennzeichneten Funktionen sind ab Werk ausgeschaltet beziehungsweise reine Anzeigen. Rückmeldungen dazu sind willkommen.
- Das Freihalten für negative Börsenpreise richtet sich nach der Prognose: Scheint die Sonne schwächer als vorhergesagt, kann abends Ladung fehlen.
- Der Weg „Heizstab der Wärmepumpe heizt im Fenster“ ist vom Hersteller Luxtronik nicht dokumentiert.
- Zwei Wallboxen mit der neuen Speicherregelung: Steht das Netzfenster der einen offen, bekommt die andere in „PV + Akku bis Untergrenze“ keinen Akku.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.6 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.5 nutzen und den Container neu erstellen. Einzelheiten stehen in der Rollback-Anleitung.

---

# E3DC-Control v5.6.5

E3DC-Control 5.6.5 ist ein Funktions- und Korrekturupdate zu 5.6.4a. Die wichtigsten Änderungen betreffen die Börsenpreise des Folgetags, die PV-Einstellungen im Config-Editor mit einer gemeinsamen Quelle für die Gesamtleistung der Anlage und die neue Speicherregelung.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Börsenpreise des Folgetags:** Fehlen bei SMARD ab 14 Uhr die Preise des nächsten Tages, ergänzt E3DC-Control die fehlenden Viertelstunden aus Energy-Charts (Gebotszone DE-LU, ohne Token) und vermerkt das als Warnung im Log. Vorhandene SMARD-Werte bleiben unverändert. Tibber, aWATTar und ENTSO-E als gewählte Quelle sind nicht betroffen.
- **PV-Einstellungen:** Ist die Tabelle „PV-Flächen und Wechselrichtergruppen“ eingerichtet, blendet der Config-Editor die Zeilen „forecast1“ bis „forecast3“ und FC1 bis FC4 aus, weil sie dann nicht wirken; ihre Werte bleiben gespeichert. Die Anleitung für das Solcast-Konto steht jetzt in der Hilfe unter „Solcast einrichten“.
- **Gesamtleistung der PV-Anlage:** Langzeit- und EEG-Auswertung, die theoretische PV-Leistung nach Sonnenstand im Dashboard und der Speicherplan nehmen die kWp bei eingerichteter Tabelle aus der Tabelle, sonst aus den Dachflächen-Zeilen, wie Prognose und Direktvermarktung. Meldet die Anlage keine Spitzenleistung, rechnet der Speicherplan jetzt mit den eingetragenen kWp statt mit einer Schätzung aus der Ladeleistung. Kennzahlen, die auf der Gesamtleistung beruhen, können sich dadurch ändern.

## Änderungen

- **Neue Speicherregelung (experimentell):** Nach erreichtem Netzladeziel, beim Warten auf das Netzladen nach Börsenpreis und im Negativpreis-Halten lässt sie die Ladegrenze offen wie die bestehende Regelung; die PV lädt weiter. Bisher galt dort die Ladegrenze der Ladekurve, und überschüssige PV ging ins Netz. Die Markt-Entladesperre für ein späteres teureres Preisfenster lädt weiter nur innerhalb der Ladekurve.
- **Config-Editor, PV-Anlage:** Der Kasten „PV-Flächen und Wechselrichtergruppen“ zeigt keine Kennungen mehr; sie stehen unter „Erweitert“. Die Solcast-Site steht mit ihrem Konto direkt bei der Gruppe bzw. bei jeder Fläche, neben dem Winkel der Ausrichtung gibt es eine Auswahl der Himmelsrichtung, und die Abrufe am Tag stehen beim jeweiligen API-Schlüssel.
- **Anlagenbild (experimentell):** Die Dachflächen kommen aus derselben Einstellung wie Prognose und Schneeschalter, mit der Bezeichnung der Gruppe und, wenn die E3DC-Flächen je einem String zugeordnet sind, mit ihrer Leistung einzeln. Die Netzkarte nennt die Netzfrequenz, etwa „Netz · 50,01 Hz“.
- **Installationszentrale, Karte der neuen Speicherregelung:** Führt die neue Regelung bei aktiver Notstromreserve, beginnt die Zeile „Führung“ mit „Notstromreserve hält“. Die Zeile der Schrankenbefunde nennt den Zeitpunkt des jüngsten Befunds. Nach einem Update beginnt der Tageszähler „Heute“ neu und nennt seinen Beginn.
- **Vergleichsbetrieb der neuen Speicherregelung:** Gibt die neue Regelung bei fehlenden Messdaten die Grenzen an das Gerät zurück oder hält sie eine aktive Entladesperre, zählt das nicht mehr als Schrankenbefund „DATEN“. Ein Lade-, Entlade- oder Netzbefehl bei fehlenden Messdaten zählt weiter als Befund.

## Bekannte Grenzen

- Energy-Charts ergänzt nur einen lückenlos an die SMARD-Werte anschließenden Folgetag; sonst bleibt es bei den SMARD-Werten.
- Neue Speicherregelung und Anlagenbild bleiben experimentell und standardmäßig ausgeschaltet.
- Die in den Release Notes zu 5.6.4 genannten Grenzen gelten weiter.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.5 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.4a nutzen und den Container neu erstellen.

---

# E3DC-Control v5.6.4a

E3DC-Control 5.6.4a ist ein Korrekturupdate zu 5.6.4. Es behebt, dass „Alle Änderungen speichern“ im Config-Editor ohne Reaktion bleiben konnte. An der Regelung ändert sich nichts.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Config-Editor:** Liegt beim Speichern der Wert eines Feldes außerhalb des erlaubten Bereichs, öffnet der Config-Editor dessen Bereich und nennt Feld und Grund neben dem Speichern-Knopf. Nach der Korrektur des Werts lässt sich wie gewohnt speichern.

## Änderungen

- **Speichern im Config-Editor:** Bisher blieb „Alle Änderungen speichern“ ohne Reaktion, wenn ein Feld in einem zugeklappten Bereich einen unzulässigen Wert enthielt, auch wenn dieser Wert schon länger gespeichert war. Ein Beispiel ist „Max SoC (%)“ des Unwetterwächters mit einem Wert unter 50.
- **PV-Aufteilung:** Das Feld „kWp“ einer Fläche nimmt beliebige Nachkommastellen an (bisher zwei).

## Bekannte Grenzen

- Der Config-Editor nennt je Speicherversuch das erste unzulässige Feld; weitere folgen nach dessen Korrektur.
- Die in den Release Notes zu 5.6.4 genannten Grenzen gelten weiter.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.4a ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.4 nutzen und den Container neu erstellen.

---

# E3DC-Control v5.6.4

E3DC-Control 5.6.4 ist ein Funktions- und Korrekturupdate zu 5.6.3. Die wichtigsten Änderungen betreffen die Marktplanung der Direktvermarktung, die SoC-Prognose bei Halten und Nachladen, die Verlaufsdiagramme und die neue Speicherregelung, die sich jetzt testweise auch bei eingeschalteter Direktvermarktung einschalten lässt.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Direktvermarktung, Ladezeitpunkt nach Preis:** Füllt die Prognose den Speicher ohnehin bis zum Ladeziel, lädt er jetzt in den billigsten Viertelstunden mit PV-Überschuss. Abschnitte davor mit höherem Verkaufspreis werden freigehalten: Das Laden des Speichers ist gesperrt, die PV wird eingespeist, die Hausversorgung aus dem Speicher bleibt möglich. Bisher sah die Marktplanung dafür nur vier Stunden voraus und lud oft schon in teureren Stunden. Deckt die Prognose den Füllbedarf nicht, fehlt sie oder liegt der Speicher unter der wirksamen Untergrenze, wird nicht freigehalten. **Trifft die Prognose nicht ein, wird der Speicher an diesem Tag nicht ganz voll.**
- **Direktvermarktung, Fenster „PV speichern“:** Ein ausdrückliches Fenster „PV speichern“ entsteht nur noch bei negativen Preisen. In günstigen Stunden mit positivem Preis lädt der Speicher im Normalbetrieb.
- **Direktvermarktung, Vorlauf:** Der Standard von „Preisfenster-Vorlauf“ beträgt jetzt 720 Minuten (bisher 240). Ein gespeicherter früherer Standard 240 wird beim Update auf 720 gesetzt; andere Werte bleiben unverändert.
- **Direktvermarktung, Einspeisen aus dem Speicher vor einem sonnigen Tag:** Füllt die Prognose den Speicher an einem kommenden Tag wieder ganz, dürfen die teuersten Abschnitte davor den Inhalt über der Untergrenze verkaufen, auch wenn nach dem Auffüllen noch höhere Preise folgen. Verkauft wird nur, wenn der Erlös nach Wirkungsgrad und Verschleiß über dem Verkaufspreis der billigsten Überschussstunde des Ladetags liegt. Notstrom-, Haus- und Nachtreserve gelten unverändert.
- **Schalter des Anlagenbilds:** „Neue Ansichten mit Anlagenbild (Vorschau)“ steht im Config-Editor jetzt unter „System › Oberfläche“; eine gespeicherte Einstellung bleibt erhalten.

## Änderungen

- **SoC-Prognose:** Hält der Speicher für teurere Stunden und ist ein späteres Nachladen geplant, zeichnet die Linie jetzt einen gemeinsamen Ablauf der Marktplanung: Halten bis zum Nachladefenster, Laden vom gehaltenen Bestand, danach weiter mit dem Bestand nach dem Laden. Das blaue Feld „Nachladen bei günstigem Preis“ endet dort, wo die Linie das Ladeziel erreicht; der Rest des Fensters erscheint als „Speicher halten“. Beginnt ein geplantes Halten nicht heute, nennt der Hinweis den Tag. Die Regelung bleibt dabei unverändert.
- **Verlaufsdiagramme:** Eine einzelne Probe ohne gültigen Messwert leert nicht mehr den ganzen Diagrammpunkt von Wallbox und Hausverbrauch; eine Unterbrechung der Aufzeichnung erscheint wie in den Tageswerten erst ab mehr als 5 Minuten als Lücke. E3DC-Control schreibt wieder zuverlässig eine Verlaufszeile je Minute.
- **Neue Speicherregelung bei Direktvermarktung (Test, Standard aus):** Mit dem Schalter „Neue Speicherregelung auch bei Direktvermarktung (Test)“ im Config-Editor unter „E3DC-Heimspeicher › Experimentelle Speicherregelung“ führt die neue Speicherregelung den Speicher auch bei eingeschalteter Direktvermarktung. Der Schalter wirkt nur zusammen mit „Neue Speicherregelung führt den Speicher (experimentell)“ und nach einem Neustart des Speicherdienstes; Ausschalten wirkt sofort. Ablauf, Rückweg und bekannte Eigenheiten stehen in der Dokumentation der Direktvermarktung, Abschnitt „Testbetrieb mit der neuen Speicherregelung“.
- **Neue Speicherregelung (experimentell):** Die Ladekurve gilt noch 20 Sekunden über die Viertelstunde, bis der Folgeplan vorliegt; die Leistungsgrenzen des Speichers werden zur Viertelstunde nicht mehr kurz freigegeben und wieder gesetzt. Beginnt die nächste Ladekurve erst an einem späteren Tag, lädt der Speicher den heutigen PV-Überschuss wie bei der bestehenden Regelung. Lädt ein Auto gewollt aus dem Netz, lädt der Speicher seinen Kurvenbedarf aus der PV weiter. „PV speichern“ der Direktvermarktung öffnet die Ladegrenze, statt einen festen Ladebefehl zu senden. Fehlt im Marktplan die Untergrenze für den Verkauf, gibt es keinen Verkaufsauftrag.
- **Vergleichsbetrieb der neuen Speicherregelung:** Der Unterschied bei „Speicherladung auf E3DC-DC begrenzen“ zählt als gewollte Abweichung. Der Vergleich hält je Abweichung fest, worauf sie wirkt. Eine Aufzeichnung der Eingangswerte lässt sich als experimentelle Funktion einschalten (Standard aus); die Datei bleibt auf dem Gerät.

## Grenzen

- Die neue Speicherregelung ist experimentell und standardmäßig aus. Bei eingeschalteter Direktvermarktung führt sie nur mit dem zusätzlichen Testschalter; dieser Betrieb ist im Feld noch nicht belegt. Verlangt eine Funktion, die sie nicht abdeckt, oder scheitert ihre Rechnung, führt bis zum nächsten Neustart des Speicherdienstes wieder die bestehende Regelung.
- Die geänderte Marktplanung ist in Tests und in Nachrechnungen ganzer Tage geprüft, im Feld noch nicht. Die Planung ist nur so gut wie die Prognose: An einem Tag mit zu optimistischer Prognose bleibt der Speicher unter dem Ladeziel.
- SoC-Prognose: Führt die Marktplanung ein späteres Nachladefenster größer aus, als sie es vorab eingeplant hat, zeigt die Linie dort noch zu wenig Nachladung.
- Die in den Release Notes zu 5.6.3 genannten Grenzen gelten weiter, soweit die Änderungen oben sie nicht ausdrücklich betreffen.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.4 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.3 nutzen und den Container neu erstellen. Anschließend „Preisfenster-Vorlauf“ der Direktvermarktung prüfen; unter 5.6.3 führt bei eingeschalteter Direktvermarktung wieder die bestehende Speicherregelung. Einzelheiten stehen in [doc/Rollback.md](doc/Rollback.md).

---

# E3DC-Control v5.6.3

E3DC-Control 5.6.3 ist ein Funktions- und Korrekturupdate zu 5.6.2. Die wichtigsten Änderungen betreffen die Einrichtung neuer Installationen, die Lastspitzenkappung an der Wallbox, den Heizstab bei Wolken und die neue Speicherregelung, die sich jetzt als experimentelle Funktion einschalten lässt.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Heizstab bei Wolken:** Ein laufender Heizstab folgt dem Sonnenanteil. Den Rest trägt der Akku nur noch aus einem Wolkenpuffer von 0,5 % der Speicherkapazität, mindestens 50 Wh; bisher lief der Heizstab ohne Sonne unbegrenzt aus dem Akku weiter. Ist der Puffer aufgebraucht, schaltet ein Shelly-Heizstab aus, eine ELWA folgt dem Sonnenanteil. Bei wechselhaftem Wetter kann das Warmwasser abends dadurch weniger heiß sein. Die Ausschalt-Schwelle „Mindestüberschuss minus 500 W“ entfällt; manuelles Vollgas belastet den Puffer nicht.
- **Lastspitzenkappung an der Wallbox:** Der Rest der laufenden Zähler-Viertelstunde begrenzt die Wallboxen jetzt in der Regelung selbst, auch beim Laden aus dem Netz; eine laufende Ladung wird darauf gesenkt. Reicht der Rest nicht für den Mindeststrom, endet die Ladung nach drei Minuten, frühestens nach der Mindestladezeit.
- **Gemeinsame Wärmeplanung entfällt:** Der experimentelle Schalter „Wärme in die Gesamtplanung einbeziehen“ entfällt. War er eingeschaltet, arbeiten PV-Pause, Quell-Erholung, der Wärmepumpenstart bei Pre-Dump und der PV-Start von iDM, Stiebel, Dimplex und SG-Ready jetzt wieder wie bei ausgeschaltetem Schalter. Tariffenster-Heizen und Negativpreis-Netzboost hängen nur noch an ihrem eigenen Schalter (Standard aus).
- **Wärmepumpe am Shelly-Pro3EM-Relais:** Eine laufende Wärmepumpe stoppt erst mehr als 5 Punkte unter dem Mindest-SoC des Heizstabs und erst nach ihrer Mindestlaufzeit; im Inselbetrieb schaltet das Relais sofort aus.
- **E3DC-Wallbox ohne Fahrzeug:** Steht eine Abschaltung an, während die Box kein Fahrzeug meldet, stellt E3DC-Control sie nur auf 6 A und sendet kein Start-/Stopp-Umschaltsignal mehr. Ein angestecktes Fahrzeug beginnt deshalb mit 6 A; ab dem nächsten Regeltakt gilt wieder die Regelung. Pause, Not-Aus und die Ladepunktsperre stoppen unverändert.
- **Neue Installation:** Die Konsole fragt nur noch die Verbindung zum E3DC und zum Schluss die Speicherregelung ab; alles Weitere wird im Browser über das Zahnrad › „Einfache Ansicht“ eingerichtet. Bestehende Installationen, das Update und die unbeaufsichtigte Installation bleiben unverändert.

## Änderungen

- **Installation:** Der Installer schlägt als Benutzer den Gerätebenutzer `local.user` vor und prüft die Verbindung sofort; bei einem Fehler fragt er nur die betroffenen Angaben erneut. Mit bestehender Verbindung übernimmt er nutzbare Speichergröße, Wechselrichterleistung, Einspeisegrenze, installierte PV-Leistung und eine gemeldete E3DC-Wallbox nach Bestätigung. Die Abfrage „Speicherregelung gleich einschalten?“ entscheidet, ob E3DC-Control den Speicher gleich nach dem Start mit Grundwerten regelt oder zunächst nur beobachtet. Die eingegebene Verbindung steht auch in der Web-Konfiguration.
- **Wallbox:** Führt E3DC-Control eine Ladung, nennt die Statuszeile die Ladefreigabe mit dem angebotenen Strom (etwa „Ladefreigabe 32 A“) statt „Wallbox führt autonom“; sie springt gegen Ladeende nicht mehr hin und her. „Negativpreis-Boost: Wallbox freigegeben“ erscheint nur noch bei negativem Preis.
- **Speicher:** Die neue Speicherregelung lässt sich als experimentelle Funktion einschalten (Standard aus): Schalter „Neue Speicherregelung führt den Speicher (experimentell)“ im Config-Editor unter „E3DC-Heimspeicher › Experimentelle Speicherregelung“, dann den angebotenen Neustart des Speicherdienstes bestätigen (Docker: Container neu starten). Die bestehende Regelung rechnet als Rückweg mit. Die Karte „Neue Speicherregelung“ in der Installationszentrale nennt Zustand und Rückweggründe im Klartext; das Diagnosepaket „Forum kompakt“ enthält Führungsstunden und Rückweggründe als feste Codes. Im Vergleichsbetrieb zählen gleich strenge Entscheidungen an der Notstrom-Vorhaltung nicht mehr als Abweichung, und bei Direktvermarktung mit Steuerung im Feldbetrieb rechnet die neue Regelung die Direktvermarktung mit.
- **Wärmepumpe und Heizstab:** Der Heizstab-Dienst misst nach einem eigenen Schaltbefehl im selben Zyklus nach; ein Shelly-Heizstab schaltet beim Start aus dem Stand nicht mehr im Takt ein und aus. Heizstab „Vollgas 2h“ pausiert im Inselbetrieb und läuft nach der Rückkehr des Netzes weiter. Während Vollgas steuert E3DC-Control ein Pro3EM-Wärmepumpenrelais weiter. „Forum kompakt“ enthält bei eingerichtetem Heizstab die letzten 20 Ein- und Ausschaltvorgänge ohne Geräteadressen.
- **Oberfläche:** Das Anlagenbild (experimentell) zeigt den Strom je Phase mit Richtung (Einspeisung mit Minuszeichen) und links oben die Außentemperatur. Die Speicherkarte im Dashboard wechselt bei aktiver Notstrom-Vorhaltung nicht mehr laufend auf „Reglerstatus fehlt oder ist zu alt“.
- **Dokumentation:** Neuer Abschnitt „Vor der Installation“ in der README und im Quickstart: Speicherkarte vorbereiten, per SSH verbinden, RSCP-Passwort und Passwort für `local.user` am Display des E3DC vergeben (mit Fotos des Menüwegs).

## Grenzen

- Die neue Speicherregelung ist experimentell und standardmäßig aus. Bei eingeschalteter Direktvermarktung führt sie nicht. Verlangt eine Funktion, die sie nicht abdeckt, oder scheitert ihre Rechnung, führt bis zum nächsten Neustart des Speicherdienstes wieder die bestehende Regelung.
- Im Feld geprüft sind in dieser Version das Anlagenbild mit Phasenrichtung und Außentemperatur auf einer Bare-Metal-Anlage sowie die Speicherführung der neuen Regelung auf zwei Bare-Metal-Anlagen; Bedienung über den Schalter, Rückweg und Anzeige im Führungsbetrieb sind in Tests geprüft. Lastspitzenkappung an der Wallbox, Heizstab mit Wolkenpuffer, das Shelly-Pro3EM-Wärmepumpenrelais, die E3DC-Wallbox ohne Fahrzeug und die neue Konsoleneinrichtung sind in Tests bzw. einer Testumgebung geprüft, im Feld noch nicht.
- Die in den Release Notes zu 5.6.2 genannten Grenzen gelten weiter, soweit die Änderungen oben sie nicht ausdrücklich betreffen.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.3 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.2 nutzen und den Container neu erstellen. Anschließend den Wallbox-Modus und den Schalter „Wärme in die Gesamtplanung einbeziehen“ prüfen; unter 5.6.2 führt wieder die bisherige Speicherregelung. Einzelheiten stehen in [doc/Rollback.md](doc/Rollback.md).

---

# E3DC-Control v5.6.2

E3DC-Control 5.6.2 ist ein Funktions- und Korrekturupdate zu 5.6.1. Die wichtigsten Änderungen betreffen das Laden bei negativen Strompreisen, die Wallbox am Hausanschluss, das Tariffenster-Heizen und den PV-Start der Wärmepumpe sowie den Config-Editor.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Negativpreis-Boost nur im Marktpfad:** Der Boost wirkt nur noch bei geöffnetem Marktpfad und einem Börsentarif mit echten Preisen, dann bei jedem negativen Gesamtpreis. Der bisherige eigene Preis-Boost-Weg und das parallele Netzladen nach Preis entfallen, ebenso die Felder Preisgrenze, Mindestdauer und SoC-Hysterese; gespeicherte Werte bleiben ohne Wirkung. Ist der Boost eingeschaltet, der Marktpfad aber geschlossen oder kein Börsentarif eingestellt, weist die Konfigurationsprüfung darauf hin.
- **Wallbox am Hausanschluss:** Gesenkt wird weiter sofort, jetzt auf ganze Ampere. Angehoben wird erst, wenn der Rahmen den höheren Strom zwei bis drei Minuten lang trägt; kurz taktende Verbraucher wie ein Induktionskochfeld lassen den Ladestrom so nicht mehr pendeln. Lädt der Akku aus dem Netz, hält die Wallbox keinen Anteil mehr für ihn frei; die Meldung „Vorrang Akku-Netzladen“ entfällt.
- **Fehlendes Budget der Speicherregelung:** Eine laufende PV- oder Akkuladung hält den Mindeststrom und endet rund 75 Sekunden nach dem letzten Budget; die eigene 45-Sekunden-Frist entfällt.
- **Config-Editor:** Die Einstellungen sind nach Bereichen gegliedert (E3DC-Heimspeicher, Peripherie mit Erzeugern und Verbrauchern, Netz & Tarif, Standort & Prognose, System). Die Suche findet Felder auch unter den bisherigen Gruppennamen; Schlüssel und Speicherweg bleiben gleich.
- **Entfallene Option:** „Gleitender Prognosehorizont“ im Zielkurven-Modus „Prognose auf 100%“ wirkte seit 5.4.3 nicht mehr und entfällt; das Verhalten ändert sich nicht.

## Änderungen

- **Speicher:** Beim Negativpreis-Boost lädt der Speicher bis zum Speicherziel aus dem Netz und hält danach ohne Entladung. Das Speicherziel ist der kleinere Wert aus „Speicher max.“ und dem Ladeziel abzüglich der nach dem Negativfenster erwarteten PV und des PV-Puffers. Die Freigabe gilt bis zum Ende des zusammenhängenden Negativfensters, auch über die Viertelstundengrenze hinweg. „Komfort-Ziel: Speicher max.“ des Ladeprofils „Komfort“ hat einen eigenen Wert.
- **Wallbox:** Im Negativpreis-Boost laden alle freigegebenen Ladepunkte in jeder geregelten Betriebsart aus dem Netz; Beobachten, Pause und Ladepunktsperre bleiben unberührt, und die Grenze des Hausanschlusses je Phase gilt weiter. Im Datenhalt zeigt eine Box, die nicht lädt, „Veraltete Daten: kein Ladestart“. Trifft das Lesen der Live-Daten genau auf ihr Erneuern, liest E3DC-Control sofort erneut. Die Doku empfiehlt, die aktive Speichersteuerung der openWB ausgeschaltet zu lassen, wenn E3DC-Control den E3DC-Speicher regelt.
- **Wärmepumpe:** Im Tariffenster-Heizen (experimentell) heizt die Wärmepumpe bei Wärmeziel „beides“ ab Fensterbeginn und wechselt kurz vor Fensterende auf Warmwasser. Warmwasser liegt außerhalb des Energiekontos und zählt nicht zum Tagesmaximum; Tagesmaximum und gezählte Energie berücksichtigen nur Minuten mit laufendem Verdichter und dessen gemessene Leistung. Wärmepumpen mit direktem Startbefehl (etwa iDM) reservieren die Startleistung erst nach der Startwartezeit, sodass der PV-Start zustande kommt. Bei Luxtronik wartet ein Wechsel zwischen Heizung und Warmwasser bei laufendem Verdichter nicht mehr auf die Wiedereinschaltsperre, und die Warmwasser-Grundstellung setzt keine Haltezeit mehr. Sole-Wärmepumpen beenden die Quell-Erholung, sobald der gemessene PV-Überschuss für den Start reicht. Die Wärmequelle „Sole“ lässt sich als Erdsonde oder Flachkollektor wählen; das bestimmt nur das Bild.
- **Oberfläche:** Die Register der Wärmepumpenseite zeigen das passende Kapitel der Konfiguration. Die Wärmepumpen-Kachel zeigt Warmwasser und Rücklauf als Markierungen und fehlende iDM-Temperaturen als unbekannt statt als 0 °C. Das Feld „Deadband kW“ der iDM-Anbindung nimmt den Standard 0,1 an und sperrt das Speichern nicht mehr. Vor der Meldung „Wallboxmessung unbekannt“ fragt das Dashboard einmal neu nach. Der Hinweis bei einem Datenausfall einer Wallbox erscheint jetzt im Dashboard. Dashboard, Handy-Ring und Anlagenbild beschriften den Hausverbrauch einheitlich als „Haus inkl. …“.
- **Neu und experimentell (Standard aus):** Die Prognose kann den Zielladen-Plan einer beobachteten openWB (Software 2.x) zeigen; das ist eine reine Anzeige. Der Energiefluss lässt sich als Anlagenbild mit Wertekarten an den Geräten und als Vollbild zeigen; unbekannte Werte erscheinen als „--“ mit Grund.
- **Diagnose und Laufzeitdaten:** Das Tarifprotokoll nennt den Haltegrund des Kanalreglers mit Endzeit, die Rücknahmezeile im Wärmepumpen-Log die zurückgenommenen Kanäle mit Besitzer und Ursache. Die Phasendatei der Wallbox wird nur noch bei einer Änderung geschrieben und der Speicherplan nur nach einer Änderung neu eingelesen; Inhalte und Verhalten bleiben gleich.
- **Neue Speicherregelung:** Sie ist weiter ausgebaut und rechnet in dieser Version weiterhin nur im Vergleichsbetrieb mit, ohne Gerätebefehle.

## Grenzen

- Der Negativpreis-Boost braucht den Marktpfad und einen Börsentarif mit echten Preisen. Mit festem Tarif oder geschlossenem Marktpfad lädt der Speicher bei negativen Preisen nicht aus dem Netz.
- Tariffenster-Heizen, Zielladen-Anzeige und Anlagenbild bleiben experimentell. Die Zielladen-Anzeige zeigt nur den Plan; die einzelnen Ladezeiten bestimmt die openWB.
- Im Feld geprüft auf einer Bare-Metal-Anlage mit E3DC-Speicher, E3DC-Wallbox, openWB Pro und Luxtronik; weitere Wallbox- und Wärmepumpentypen sowie Docker in Tests bzw. einer Testumgebung. Der PV-Start von Wärmepumpen mit direktem Startbefehl und das verzögerte Anheben am Hausanschluss während des Akku-Netzladens sind in Tests geprüft, im Feld noch nicht.
- Die in den Release Notes zu 5.6.1 genannten Grenzen gelten weiter, soweit die Änderungen oben sie nicht ausdrücklich betreffen. Die dort genannte Grenze zum Tariffenster-Heizen (Heizen wartet auf Warmwasser) entfällt.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.2 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.1 nutzen und den Container neu erstellen. Anschließend Wallbox-Modus, Hausabsicherung, Negativpreis-Boost und die Einstellungen des Tariffenster-Heizens prüfen. Einzelheiten stehen in [doc/Rollback.md](doc/Rollback.md).

---

# E3DC-Control v5.6.1

E3DC-Control 5.6.1 ist ein Korrektur- und Funktionsupdate zu 5.6.0. Die wichtigsten Änderungen betreffen die Wallboxmessung, den Phasenschutz am Hausanschluss, die native E3DC-Wallbox, das Tariffenster-Heizen der Wärmepumpe und die SoC-Prognose.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Wallboxleistung nur aus der Box selbst:** Jede Wallboxleistung zählt nur mit einer frischen Messung der Box (zehn Sekunden gültig). Fehlt sie, gilt die Leistung als unbekannt statt 0 W, und der Hausverbrauch heißt dann „Haus inkl. Wallbox (unbekannt)“. Die Wallboxleistung aus einem Shelly-Zähler und aus Home Assistant (`e3dc/in/wallbox/power_w`) zählt nicht mehr. Eine reine Messwallbox bleibt über „Wallbox-Leistung per MQTT“ mit dem Wallbox-Typ „Keine“ möglich; Doku und MQTT-Assistent nennen diesen Weg.
- **Messlückenregel entfällt:** Fehlt die Messung einer Wallbox, regelt der Hausakku wie ohne diese Wallbox; die Notstromreserve bleibt geschützt. Lädt das Auto in der Lücke weiter, kann es den Hausakku bis zur Notstromreserve nutzen.
- **Phasenschutz am Hausanschluss:** Folgt eine Wallbox einer Absenkung nicht, stoppt E3DC-Control sie genau einmal, 30 Sekunden nach der Absenkung über dem Anschluss oder 20 Sekunden danach über dem 1,3-fachen Anschlussstrom. Eine Box, die der Absenkung folgt, stoppt weiterhin nicht. Eine abweichende Einstellung in der Hersteller-App (openWB Pro, go-e) stellt E3DC-Control zurück, statt zu stoppen.
- **Fehlende Phasenwerte:** Fehlen bei laufender Ladung die Phasenwerte des E3DC-Leistungsmessers, hält die Box den Mindeststrom, und die Ladung endet nach 60 Sekunden statt nach fünf Minuten.
- **Tariffenster-Heizen (experimentell):** Im Tariffenster nutzt der Netzbezug-Stopp der Wärmepumpe den eingetragenen elektrischen Profilwert der Wärmepumpe als Grenze, mindestens 2,5 kW, solange Tarifaufträge sie führen oder noch kein Auftrag sie führt. Außerhalb des Fensters und für die übrigen Boost-Arten bleibt die Grenze bei 2,5 kW; der Hausanschluss wirkt als Summe und je Phase unverändert sofort.
- **Gelernte Ladeleistung:** Beim Update auf 5.6.1 beginnt die gelernte Ladeleistung je Ladezustand noch einmal mit Startwerten; danach bleibt sie über Updates und Dienstneustarts erhalten.

## Änderungen

- **Wallbox:** Dashboard und Wallbox-Seite zeigen eine Wallboxmessung nur, solange sie frisch ist; danach „Wallboxmessung unbekannt“ mit Ursache oder Prüftipp. Die Frist gilt nach der Uhr der Anlage. Ohne angeschlossenes Fahrzeug, in „Beobachten“ und während „Akku bis Abfahrt“ fragt E3DC-Control die Wallbox mit höchstens vier Sekunden Pause ab, damit die Messung dort zwischen zwei Abfragen nicht abläuft. Je Ladepunkt zählt genau ein Leistungswert; eine Abweichung zwischen E3DC-Gesamtsumme und Einzelmessung ist nur ein Hinweis in der Diagnose. Die Wallbox-Karte unterscheidet eine Absenkung am Hausanschluss, den Vorrang des Akku-Netzladens und den Höchststrom der Ladestation. Bei der E3/DC Multi Connect rechnet die Hausanzeige wie bei allen E3DC-Wallboxen. Scheitert das Speichern auf der Wallbox-Seite an einem gleichzeitigen Speichervorgang, wiederholt die Seite es einmal und nennt sonst den Grund statt eines Fehlercodes.
- **Native E3DC-Wallbox:** Eine Stoppflanke geht nur bei frisch bestätigtem „nicht abgebrochen“ hinaus, eine Startflanke nur bei frisch bestätigtem „abgebrochen“. Fehlt das eindeutige Bit, bleibt der Wunsch erhalten, bis die Box ihren Zustand meldet; ein Stopp kann eine gesperrte Box so nicht versehentlich freigeben. Phasenmessungen bis 9 152 W gelten als gültig; fehlende Kanäle ergeben keine gemessene Nullleistung.
- **Wärmepumpe:** Das Tariffenster-Heizen startet auch, wenn der Akku im Fenster aus dem Netz lädt, ruht oder nach dem Netzladen mit gesperrter Entladung gehalten wird, auch an der Notstromreserve; bei Inselbetrieb stoppt die Wärmepumpe weiter. Belegt die Speicherregelung, dass der Akku die Wärmepumpe nicht speist, gilt der Mindest-Ladestand für Boosts im Fenster nicht. Ist nur Warmwasser zu bereiten, findet die Planung wieder einen Start im Fenster. Ein Shelly-Pro3EM-Relais der Wärmepumpe nimmt E3DC-Control auch nach einem Neustart vor dem Stellen der Uhr im normalen Ablauf wieder zurück.
- **Speicher:** Die SoC-Prognose zeigt ein geplantes späteres Halten mit dem voraussichtlichen Beginn und rechnet in einer Halteviertelstunde mit späterem Netzladen wie ohne Halten. Eine Schneemeldung beendet den PV-Tag nicht mehr; tatsächlicher PV-Überschuss lädt den Akku. Die gelernte Netzladeleistung bleibt über Updates und Dienstneustarts erhalten. Der Hausverbrauch ohne Auto behält sein Vorzeichen; wo ein Recht entsteht, rechnet E3DC-Control mit einer Hauslast nicht unter 0.
- **Prognose:** Eine leer gespeicherte Liste „PV-Flächen und Wechselrichtergruppen“ schaltet die PV-Prognose nicht mehr ab. Eine Schneemeldung lässt sich verlängern; bis zur Übernahme zeigt die Karte „Schnee neu gemeldet, wird übernommen“.
- **Anzeige und Diagnose:** Die Tagesstatistik überbrückt Lücken bis fünf Minuten; bei längeren Lücken nennt die Kachel die Minuten. Das Diagnosepaket enthält die bereinigte Liste der PV-Flächen. Hilfe und Hinweis zur Fallback-Reserve sagen, dass sie nur die Entladung sperrt.
- **Laufzeitdaten:** Bei einem gleichzeitigen Austausch der Live-Datei liest E3DC-Control sie sofort erneut.

## Grenzen

- Eine Wallbox ohne Messwerte lässt sich nicht regeln. Lädt das Auto während einer Messlücke weiter, kann es den Hausakku bis zur Notstromreserve nutzen.
- Tariffenster-Heizen bleibt experimentell. Im Fenster kann die Wärmepumpe mit ihrer eingetragenen Höchstleistung aus dem Netz laufen; der Hausanschluss je Phase begrenzt weiterhin sofort.
- Im Feld geprüft auf einer Bare-Metal-Anlage mit E3DC-Speicher, E3DC-Wallbox, openWB Pro und Luxtronik; weitere Wallbox- und Wärmepumpentypen sowie Docker in Tests bzw. einer Testumgebung. Pause, Not-Aus und Ladepunktsperre an der nativen E3DC-Wallbox sind für diese Version in Tests geprüft, bei laufender Ladung im Feld noch nicht.
- Tariffenster-Heizen: Ist Warmwasser zu bereiten, wartet ein Heizauftrag bis nach dem Warmwasser; die Zeit vom Fensterbeginn bis zum geplanten Warmwasserstart bleibt ungenutzt.
- Die in den Release Notes zu 5.6.0 genannten Grenzen gelten weiter, soweit die Änderungen oben sie nicht ausdrücklich betreffen. Die dort genannten Grenzen zum Shelly-Pro3EM-Relais nach einem Neustart und zur Phasenleistung der E3DC-Wallbox entfallen.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.1 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.6.0 nutzen und den Container neu erstellen. Anschließend Wallbox-Modus, Hausabsicherung und die Einstellungen des Tariffenster-Heizens prüfen. Einzelheiten stehen in [doc/Rollback.md](doc/Rollback.md).

---

# E3DC-Control v5.6.0

E3DC-Control 5.6.0 ist ein Funktions- und Korrekturupdate zu 5.5.9. Die wichtigsten Änderungen betreffen die Wallbox-Regelung am Hausanschluss, den neuen Schneeschalter je Dachfläche, das nächtliche Training der Verbrauchsprognose, das Netzladen bei Börsentarifen und den Börsenpreis-Index.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Hausanschluss ohne Leistungsfaktor-Zuschlag:** Gemessene Hauslast und Wallboxströme gehen ohne den bisherigen Faktor 0,9 in den Rahmen je Phase ein. Die Einstellung „Leistungsfaktor-Reserve Fremdlast“ entfällt; ein gespeicherter Wert bleibt ohne Wirkung. Der unter „Hausabsicherung“ eingetragene Anschlussstrom gilt damit ohne Abschlag.
- **Wallboxen sinken statt zu stoppen:** Wird der Rahmen je Phase kleiner, etwa durch einen Lastsprung im Haus oder eine weitere angesteckte Box, sinken die Wallboxen auf den Mindeststrom. Eine dabei verbleibende Überschreitung bis 30 Sekunden und bis zum 1,3-fachen Anschlussstrom ist zulässig; länger oder höher stoppt der Phasenschutz wie bisher.
- **Börsenpreis-Index statt Eco-Score:** Der Wert heißt jetzt Börsenpreis-Index und erscheint nur noch bei Festpreis, Octopus Heat und Spezialtarif. Der Schalter „Eco“ im Ladeplan heißt „Niedrigen Börsenpreis bevorzugen“ und steht nur bei diesen Tarifen zur Wahl; bei dynamischem Tarif bestimmt allein der Tarifpreis die geplanten Stunden. Wer die Linie im Preis-Diagramm ausgeblendet hatte, blendet sie einmal neu aus.
- **Netzladen bei Börsentarifen:** Unterscheiden sich die Preise im günstigen Fenster, lädt der Speicher den Auftrag als einen Block zum günstigsten Preis im Fenster statt zuerst ein Drittel am Fensteranfang. Bei gleichem Preis im Fenster (Octopus Heat, Spezialtarif) bleibt der bisherige Ablauf.
- **Verbrauchsprognose:** Das Training ist jede Nacht ab 03:00 Uhr fällig statt einmal je Woche am Sonntag.
- **HA-Zweitsystem:** Der Ersatzrechner übernimmt die Regelung nicht automatisch, auch nicht bei eingeschaltetem „Auto-Failover“. Er meldet einen erkannten Kontaktverlust zum Hauptrechner einmal je Unterbrechung über die eingerichteten Kanäle für Systemwarnungen und bleibt auch nach einem Neustart im Warm Standby. Die Voraussetzungen für einen Rollenwechsel beschreibt die HA-Dokumentation.
- **Heizstab-Netzboost:** Die Einstellung „nur Prognose-Defizit“ entfällt; der Netzboost war schon bisher auf den vorhergesagten fehlenden Wärmebedarf begrenzt.
- **Eigene Auswertungen:** `storage_plan.json` enthält die Felder `optimization_score`, `pure_eco_score` und `eco_score_available` nicht mehr, `wallbox_native.json` das Feld `eco_score` nicht mehr.

## Änderungen

- **Wallbox:** Ein gestecktes Auto, das keinen Strom zieht, etwa weil es voll ist, behandelt E3DC-Control wie eine Box ohne Auto; eine zweite Wallbox am selben Hausanschluss bekommt den Rest. Eine Wallboxmessung gilt erst über 110 % des Höchststroms als Störung, etwa 32,4 A an einer openWB Pro mit 32 A zählt jetzt als gültige Messung. Steckt das Auto und lädt nicht, rechnet der Ladeplan mit dem letzten Cloud-Ladestand dieser Stecksitzung weiter, statt auf 0 % zurückzufallen. Eine Planung „Frühestens ab: Jetzt“ mit einer schon vergangenen Fertig-Uhrzeit gilt für den nächsten Tag. Laden zwei Wallboxen einphasig auf derselben Netzphase, nennt der Hinweis die Abhilfe.
- **Wallbox-Seite:** kurze Meldungen bei Fehlern, elektrischen Grenzen oder wenn ein Fahrzeug trotz Freigabe nicht lädt; Pause, Ladepunktsperre und Not-Aus sind in beiden Ansichten erkennbar.
- **Neu: Schneeschalter.** Liegt Schnee auf den Modulen, rechnet die PV-Prognose nach „Schnee melden“ (Dashboard-Ansicht „Nur Prognose“, mobil auf der Seite „Prognose“) für die betroffenen Dachflächen mit 0; Speicherplan, Netzladen, Ladekurve, Pre-Dump und Wallbox-Planung sehen denselben Wert. Die Strings je Dachfläche werden im Config-Editor unter „Standort & PV-Prognose“ zugeordnet; Flächen ohne Zuordnung teilen sich einen Schalter je Wechselrichter. Solcast-Anlagen lassen sich einer Gruppe oder einer einzelnen Fläche zuordnen. Die Meldung endet bei ausreichend Licht von selbst, spätestens nach 72 Stunden; „Schneemeldung beenden“ beendet sie jederzeit von Hand.
- **Prognose:** Open-Meteo liefert Strahlungswerte für alle Dachflächen und gewichtet die Wettermodelle je Fläche. Die Zeitumstellung und die Stunden nach Mitternacht ordnet die Prognose richtig zu. Nach jedem Training rechnet E3DC-Control die Verbrauchsprognose sofort mit dem neuen Modell. Die SoC-Prognose erklärt den Anlauf des Akkus an den Netzladepunkten.
- **Speicher:** Rückt der PV-Beginn nach der ersten Tagesplanung nach vorn, endet das Pre-Dump-Fenster früher. Der Marktpfad stuft Viertelstunden bei dynamischem Tarif allein nach dem Abrechnungspreis ein. Fehlende RSCP-Werte für Akkugrenzen, Reserveenergie, Abregelung und Heizstableistung gelten als unbekannt; gemessene 0 W bleiben gültig.
- **Direktvermarktung:** Den Preis-Score berechnet E3DC-Control immer selbst aus den Marktpreisen des Planungszeitraums.
- **Heizstab:** Der schaltende Dienst prüft einen separaten Shelly-EVU-Kontakt im selben Zyklus; bei bestätigtem Aus oder fehlender gültiger Rücklesung sperrt er den Start.
- **Wärmepumpe:** Dimplex erkennt den Verdichterstatus bei eingestellter 0-basierter Adresse wieder richtig und liest die Betriebsstunden passend dazu. Bei einer Shelly-SG-Ready-Wärmepumpe mit separatem EVU-Pausekontakt bleibt ein EVU-Aus, das E3DC-Control nicht selbst gesetzt hat, bestehen; ein Boost startet dann nicht, ebenso ohne gültige Rücklesung des Kontakts.
- **Anzeige:** „Tarifvorschau“ in der Desktop-Navigation und im Mobilmenü; neutrale Ansprache in Hinweisen, Hilfe und Installer.
- **Diagnose:** „Forum kompakt“ enthält die bereinigte Stundentabelle des Vergleichsbetriebs; die Wärmediagnose zählt belegte nächtliche Verdichterläufe aus dem Netz.

## Grenzen

- Sinken die Wallboxen auf den Mindeststrom, kann der Hausanschluss bis 30 Sekunden und bis zum 1,3-fachen Anschlussstrom über dem eingetragenen Wert liegen.
- Das automatische Ende einer Schneemeldung braucht für mindestens die Hälfte einer Prognose-Viertelstunde gültige Messwerte; eine automatische Schnee- oder Nebelerkennung gibt es nicht.
- Wärmepumpe über das Relais eines Shelly Pro3EM: Startet der Dienst neu, während E3DC-Control das Relais eingeschaltet hat, und liegt die Systemuhr dabei hinter der gespeicherten Startzeit (etwa auf einem Raspberry Pi ohne Echtzeituhr vor der Zeitsynchronisation), nimmt E3DC-Control das Relais bei „Automatik an“ nicht von selbst zurück. „Aus“ in der Oberfläche schaltet es weiterhin ab.
- Bei der E3DC-Wallbox gilt für die ausgelesene Phasenleistung weiter die Grenze von 8 320 W je Phase; echte Messwerte bei 32 A liegen darunter.
- Im Feld geprüft auf einer Bare-Metal-Anlage mit E3DC-Speicher, E3DC-Wallbox, openWB Pro und Luxtronik; weitere Wallbox- und Wärmepumpentypen sowie Docker in Tests bzw. einer Testumgebung.
- Die in den Release Notes zu 5.5.9 genannten Grenzen gelten weiter, soweit die Änderungen oben sie nicht ausdrücklich betreffen.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.6.0 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.5.9 nutzen und den Container neu erstellen. Den Schneeschalter kennt 5.5.9 nicht; eine laufende Schneemeldung endet mit dem Rückfall. Anschließend Hausabsicherung, Wallbox-Modus, Ladeplan und die Solcast-Zuordnung prüfen. Einzelheiten stehen in [doc/Rollback.md](doc/Rollback.md).

---

# E3DC-Control v5.5.9

E3DC-Control 5.5.9 ist ein Funktions- und Korrekturupdate zu 5.5.8. Die wichtigsten Änderungen betreffen den Zugriff von außen ohne Web-PIN, das Dashboard im Heimnetz mit Web-PIN, den einfacheren Wallbox-Start, die Netzladeplanung auf langsameren Geräten, die Suche in Einstellungen und Dokumentation sowie den Einrichtungsstand in der Installationszentrale.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Zugriff über Domainnamen und öffentliche IP-Adressen nur mit Web-PIN:** Ohne Web-PIN weist E3DC-Control Zugriffe über eigene Domain, DynDNS, MyFRITZ, Reverse-Proxy oder Portfreigabe ab, frühestens 14 Tage nach dem ersten solchen Zugriff; bis dahin zeigt die Oberfläche oben einen Hinweis mit dem Datum. Private IP-Adressen, lokale Namen und Tailscale bleiben frei. Zum Freischalten die Oberfläche im Heimnetz öffnen und im Config-Editor unter „Sicherheit, Webansicht & Updates“ im Bereich „Sicherheit“ eine Web-PIN setzen oder „Domainzugriff ohne Web-PIN“ bewusst auf „Ja, bewusst ohne Web-PIN“ stellen.
- **Dashboard im Heimnetz mit Web-PIN:** Live-Daten, Diagramme, Prognose und Tagesstatistik sind im Heimnetz ohne Anmeldung sichtbar. Kostenhistorie, Einstellungen und Schaltfunktionen verlangen weiterhin die PIN. Über `localhost` verlangt E3DC-Control die Anmeldung; für eine Anzeige direkt am Gerät die Heimnetz-Adresse öffnen. Ersetzt ein Reverse-Proxy oder eine Docker-Portweiterleitung Absender und Namen durch lokale Werte, ist der Zugriff von außen nicht erkennbar; in diesem Fall den öffentlichen Namen durchreichen lassen oder ein VPN nutzen.
- **Feste E3DC-Wallboxen ohne eigene Phasenumschaltung (Easy Connect, Multi Connect ohne efy-Automatik):** Die 6-A-Phasenerkennung entfällt. Ein einphasiges Fahrzeug ohne einphasiges Profil startet im PV-Modus erst ab 4,14 kW. Für einphasige Fahrzeuge deshalb ein Fahrzeugprofil mit einer Phase wählen.
- **PV-Start der Wallbox:** Der Start wartet auf 60 Sekunden ausreichenden Überschuss; eine zusätzliche Akkureservierung für den Start gibt es nicht mehr.
- **Schalter mit Standard „ein“:** Der Config-Editor zeigt bei Direktvermarktung, openWB und Heizstab-Netzboost Schalter ohne gespeicherten Wert jetzt so, wie E3DC-Control sie anwendet. Auf bestehenden Anlagen mit Direktvermarktung oder openWB lohnt ein Blick auf diese Schalter, weil sie früher beim ersten Speichern ausgeschaltet wurden.
- **Marktpfad:** „Netzdienlichen Eco-Modus aktivieren“ heißt jetzt „Marktpfad öffnen: bei niedrigen Preisen laden (netzdienlich)“. Die gespeicherte Einstellung und die Regelung bleiben unverändert.
- **Lastspitzenkappung (ab Werk aus):** Unterhalb der Speicherschwelle rechnet E3DC-Control die Entladegrenze alle 30 Sekunden aus dem Netzbezug der laufenden Viertelstunde. Der momentane Netzbezug darf zeitweise über der Grenze liegen, solange die Viertelstunde reicht. „Freigabe-Entprellung“ entfällt.

## Änderungen

- **Wallbox:** Nach einer Datenstörung läuft eine Ladung nach zehn Sekunden gültiger Daten weiter. Eine fest dreiphasige Wallbox startet im PV-Modus auch, wenn sie in Ruhe eine Phase meldet. Eine feste E3DC-Wallbox mit höchstens 17 A beginnt die Ladung mit Netzfreigabe auch ohne Phasenangabe am Fahrzeug; bisher verwarf E3DC-Control den Startbefehl. openWB Pro mit „Schneller Start (6 A)“: Ab der zweiten Stecksitzung gelten Mindestladezeit und Unterdeckung wie bei jeder Ladung. Startet ein Fahrzeug nachts ohne Freigabe selbst, endet die Ladung nach der Mindestladezeit. Pause und Ladepunktsperre gelten auch bei nicht lesbarer Konfigurationsdatei.
- **Hausabsicherung:** Die Ladeleistung zählt nach den gemessenen Phasenleistungen der Wallbox; eine kurze Null im Phasenstrom einer openWB Pro gibt keine Phase mehr frei. Meldet eine openWB Pro beim Anlaufen kurz eine oder zwei Phasen, zählt nach einem eigenen Start weiter die bestätigte Phasenzahl, höchstens 30 Sekunden.
- **Netzladeplanung:** Die Phasenwerte zählen mit ihrem Alter beim Lesen. Auf langsameren Geräten gelten Puffer, Pause und Hauptblock damit wie auf schnelleren; bisher konnte der Speicher zu Beginn eines Preisfensters ohne Pause bis zum Ziel laden. Spätere Fenster rechnet die Planung mit der eingestellten Ladeleistung und lernt die Leistung erst nach Anlauf und Rampe. Netzladen läuft auch ohne Netzwert weiter, solange gültige Phasenwerte vorliegen.
- **Speicher:** Ohne aktive Einspeisegrenze gilt Export nicht mehr als Abregeldruck, die Ladegrenze pendelt dort nicht mehr.
- **Direktvermarktung:** Der Verkauf aus dem Akku pendelt nicht mehr, wenn die Hauslast nach PV über der geplanten Entladeleistung liegt. Ist der Hauswert unbekannt, beginnt kein Verkauf.
- **Lastspitzenkappung:** Die Entladegrenze bleibt bei gleichbleibender Last ruhig, kleine dauerhafte Überschreitungen werden in derselben Viertelstunde ausgeglichen, und die Netz-Nachladung des Puffers hält die Viertelstundengrenze auch bei verzögerter Akkumeldung ein.
- **Prognose:** Der Korrekturfaktor der ML-Verbrauchsprognose gleicht dauerhafte Abweichungen vollständig aus. Ein verpasstes wöchentliches Training wird nachgeholt; scheitert es, bleibt die Verbrauchsprognose mit dem bisherigen Modell erhalten.
- **Wärmepumpe:** Dimplex liest den Verdichterstatus aus dem Ausgang „Verdichter 1“ und zeigt die Betriebsstunden auf der Wärmepumpen-Seite.
- **Suche:** Der Config-Editor findet Einstellungen auch über Hilfetexte; die Hilfeseite durchsucht die mitgelieferte Dokumentation ohne Internet.
- **Einrichtungsstand:** Die Installationszentrale zeigt, was eingerichtet ist, was fehlt und was auffällt, mit Sprung zum Feld.
- **Config-Editor:** Zustandszeile beim Marktpfad, Hinweis auf ausgeschaltete Zusatzschalter beim Einschalten der Direktvermarktung, Heizstab-Netzboost nur mit Heizstab, zwei wirkungslose Pre-Dump-Felder ausgeblendet. Die Konfigurationsprüfung warnt bei Wärmepumpen mit direkter Sollwertvorgabe nicht mehr vor der Start-Verzögerung; bisher erschien diese Warnung schon bei der Grundeinstellung. Gespeicherte Werte bleiben erhalten.
- **Neuinstallationen** speichern den Marktpfad geschlossen und „Speicher“ im Preis-Boost ausgeschaltet. Bestehende Anlagen behalten ihre Einstellung.
- **Diagramme:** Marktlinie auch ohne aktuelle Speicheraktion, knapp unter der Reserve und direkt nach einem Planwechsel; an der Viertelstunde in der ersten Minute neutral „Plan wird aktualisiert“. Die Prognose flackert beim minütlichen Abruf nicht mehr und lädt auch nach einem gescheiterten Abruf weiter. Die Tarifvorschau rechnet spätere günstige Fenster ein.
- **Neue Speicherregelung im Vergleichsbetrieb:** berechnet jetzt auch Direktvermarktung, Pre-Dump, Lastspitzen, Preis-Boost, geplante Lasten und das Verbraucherbudget selbst; sie steuert weiterhin keine Geräte.
- **Diagnose:** Die Regelruhe meldet den Entladungsschutz der Wallbox nicht mehr als Konflikt im Speicher-Entscheidungspfad.

## Grenzen

- Die Zugriffssperre ersetzt keine Web-PIN: Verdeckt ein Reverse-Proxy oder eine Docker-Portweiterleitung Absender und Namen, ist ein Zugriff von außen nicht erkennbar.
- Läuft die Erholung nach einer Datenstörung beim Ablauf der 300-Sekunden-Frist noch, endet die Ladung bis zu rund zehn Sekunden später; der Strom bleibt bis dahin unverändert.
- An der openWB Pro gilt bei einem Ladebeginn ohne eigenen Start, etwa durch das Fahrzeug selbst, weiterhin die Meldung der Box; der Strom einer zweiten Wallbox kann dabei für wenige Sekunden sinken.
- Lastspitzenkappung: Ein Lastsprung wirkt bis zum nächsten Takt (höchstens 30 Sekunden) und wird in derselben Viertelstunde ausgeglichen; eine einzelne ungültige Messung setzt die Kappung bis zur nächsten Viertelstunde aus.
- Dimplex: Der Verdichterausgang ist an den Datenpunktlisten der Softwarefamilien H, J, L und M ausgerichtet; für andere Stände gilt die Leistungsschwelle.
- Pre-Dump: Verschiebt sich die PV-Prognose nach der ersten Tagesplanung nach vorn, kann das Vorab-Fenster über den Beginn der Ladekurve hinaus offen bleiben; so lange ist das PV-Laden gesperrt, und der Speicher entlädt nicht tiefer als geplant.
- Eine einphasig angeschlossene efy mit höchstens 17 A braucht für den Start mit Netzfreigabe ein einphasiges Fahrzeugprofil.
- Die neue Speicherregelung läuft nur im Vergleichsbetrieb; der Vergleich beschreibt Entscheidungen, keine gemessene Wirkung.
- Im Feld geprüft auf einer Bare-Metal-Anlage mit E3DC-Speicher, E3DC-Wallbox und openWB Pro; weitere Wallbox- und Wärmepumpentypen sowie Docker in Tests bzw. einer Testumgebung.
- Die in den Release Notes zu 5.5.8 genannten Grenzen gelten weiter, soweit die Änderungen oben sie nicht ausdrücklich betreffen.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.5.9 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter. Die 14 Tage bis zur Zugriffssperre zählen auch beim Sprung über mehrere Versionen ab dem ersten Zugriff von außen.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.5.8 nutzen und den Container neu erstellen. Anschließend Web-PIN, Fahrzeugprofile, Pause, Ladepunktsperre und Wallbox-Modus prüfen. Einzelheiten stehen in [doc/Rollback.md](doc/Rollback.md).

---

# E3DC-Control v5.5.8

E3DC-Control 5.5.8 ist ein Funktions- und Korrekturupdate zu 5.5.7. Die wichtigsten Änderungen betreffen den gemeinsamen Anschlussrahmen für Akku-Netzladen und Fahrzeuge, die Wallbox in der Haltezone über der Akku-Untergrenze, den Ablauf des Markt-Netzladens, die Zeitbasis der PV-Prognose und den Schutz gespeicherter Zugangsdaten.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.
- **Domainzugriff ohne Web-PIN (Übergang):** Wird die Oberfläche ohne Web-PIN über einen Domainnamen geöffnet (eigene Domain, DynDNS, MyFRITZ, Reverse-Proxy), zeigt E3DC-Control ab dieser Version oben einen Hinweis. **Ab der nächsten Version ist dieser Zugriff nur noch mit Web-PIN möglich.** IP-Adressen, lokale Namen (etwa „.local“, „.fritz.box“, „.lan“) und Namen unter „.ts.net“ bleiben immer frei. Im Config-Editor unter „Sicherheit, Webansicht & Updates“ im Bereich „Sicherheit“ entweder „Web-PIN“ setzen oder „Domainzugriff ohne Web-PIN“ bewusst auf „Ja, bewusst ohne Web-PIN (weiter wie bisher)“ stellen; dann entfallen Hinweis und spätere Sperre. Ohne Web-PIN kann dann jede im Browser geöffnete Webseite, die einen Domainnamen auf die Anlage umleitet, die Oberfläche bedienen. Mit Web-PIN fragt die Oberfläche nach einer Pause ohne Aufruf (meist 24 Minuten) oder nach dem Schließen von Browser bzw. App erneut nach der PIN.
- **Gespeicherte Zugangsdaten:** Config-Editor und Seite „Wallbox“ liefern gespeicherte Passwörter, PINs, Token und Schlüssel nicht mehr als Feldwert an den Browser. Ein leer gelassenes Geheimnisfeld behält den gespeicherten Wert; „Wert löschen“ entfernt ihn ausdrücklich. Kontonamen, die nicht als Geheimnis gelten, bleiben lesbar und bearbeitbar. „Raw Download“ bleibt mit gesetzter Web-PIN und Bestätigung verfügbar.
- **Phasenwerte:** Die Option „Phasen invertieren“ entfällt; E3DC-Control übernimmt die gemessenen Vorzeichen unverändert. Ohne eindeutige Netzzählerrolle des E3DC bleiben die Phasenwerte unbekannt, und Netzladen beginnt nicht. Meldet die Seite „Wallbox“ „Keine Phasenwerte vom E3DC-Leistungsmesser“, im Config-Editor unter „E3DC System-Verbindung“ das Feld „Wurzelzähler / PM-Index“ prüfen.
- **Wärmepumpe im Hauswert:** Die automatische Auswahl entfällt. Bisher automatische, leere oder unbekannte Werte gelten als „Wärmepumpe steckt im Hauswert“. Liegt die Wärmepumpe außerhalb des E3DC-Hausverbrauchs, im Config-Editor bei „Wärmepumpe im Hauswert“ die Auswahl „Wärmepumpe getrennt gemessen“ treffen.
- **Messfristen:** Speichermesswerte und die E3DC-Messdaten von Wallbox, Wärmepumpe und Heizstab gelten fest zehn Sekunden ab dem Messzeitstempel. Die bisherigen Einstellungen zu Speichermessfrist, Wallbox-Messfrist, Sprungprüfung und Regel-Ladestand wirken nicht mehr.
- **PV-Prognose:** Nach dem Update verwirft E3DC-Control einmalig inkompatible Anbieter-Zwischenspeicher. Ein erfolgreicher Solcast-Neuabruf benötigt je Site einen Abruf aus dem Tageskontingent. Die Tagessumme von Forecast.Solar kann sich durch die Zuordnung zu den Erzeugungsstunden ändern.
- **Config-Editor:** Web-PIN, „Domainzugriff ohne Web-PIN“ und Config-Schutz stehen im neuen Bereich „Sicherheit“; die Gruppe heißt jetzt „Sicherheit, Webansicht & Updates“.
- **Docker:** Ein über die Weboberfläche angeforderter Dienstneustart startet den gesamten Container und damit alle Dienste neu.
- **Klassische Installation:** Voraussetzung ist Python 3.10 oder neuer, beispielsweise Raspberry Pi OS Bookworm oder neuer; ein 64-Bit-Betriebssystem wird empfohlen.

## Änderungen

- **Hausanschluss und Netzladen:** Akku-Netzladen und geregelte Fahrzeuge teilen sich das Phasenbudget; der Akku hat Vorrang. E3DC-Control berechnet den Rahmen aus der höchsten Grundlastphase der Phasenwerte des E3DC-Leistungsmessers, nachdem die eigene Akkuleistung und frisch gemessene geregelte Fahrzeuganteile einmal herausgerechnet sind. Bei gültig gemeldeter einphasiger Speicheranbindung rechnet das System einphasig. Ohne gültige frische Phasenwerte beginnt kein Netzladen; Netzsaldo und Hausverbrauch ersetzen sie nicht.
- **Wallbox in der Haltezone:** In „PV + Akku bis Untergrenze“ und in „Sofort bis Preislimit“ ohne Preisfenster führt E3DC-Control die Wallbox in der Haltezone direkt über der Hausakku-Untergrenze nach dem PV-Rahmen des Speichers. Der Akku überbrückt Übergänge bis zum normalen Unterdeckungsstopp ohne zusätzliche Entladegrenze oder eigenes Energiekonto. Das Wolkenkontingent gilt in „PV-Kurve ruhig“ nur unterhalb des Kurvenkorridors.
- **Wallbox-Regelung:** E3DC-Control senkt eine frisch gemessene laufende Ladung bei Bedarf auf den Mindeststrom ab, ohne dass eine zusätzliche Haltebindung das verzögert. Ein wiederholt angebotener Phasenwechsel, den die Wallbox nicht ausführt, verzögert den Stopp nach drei Minuten Unterdeckung nicht mehr. Fehlt die Statusmeldung einer externen Wallbox für einen Takt, gilt das als ungültige Messung; eine gesperrte Speicherentladung für die Wallbox bleibt dann bestehen. Nach einem Stopp zeigt die Wallbox-Karte den Sollstrom 0 A statt eines nachlaufenden Rücklesewerts.
- **openWB und Fahrzeugvorlagen:** Wechselt der Nutzer an einer openWB Pro nach dem 0-A-Schritt eines Phasenwechsels und vor dem Senden des neuen Phasenziels auf „Beobachten“, verwirft E3DC-Control die noch nicht gesendete Phasenentscheidung und entscheidet nach der Rückkehr neu. Eine openWB als Secondary gibt Regel- und Stoppbefehlen Vorrang vor dem Heartbeat. Unter „Eigene Fahrzeug-Vorlagen“ auf der Seite „Wallbox“ speichert E3DC-Control die geänderte Ladeleistung und übernimmt sie für zugeordnete Ladepunkte; beim Verknüpfen eines erkannten Fahrzeugs bleiben Name und technische Werte der Vorlage erhalten.
- **Pre-Dump in die Wallbox** (Schalter „Wallbox“ im Bereich Pre-Dump, ab Werk aus): Bei wirksamem Pre-Dump verwendet E3DC-Control für freigegebene Wallboxen dessen Boden als Akku-Untergrenze, begrenzt durch Notstromreserve und eine gültige Geräteuntergrenze. Danach gilt wieder die unveränderte Wallbox-Einstellung. Die bisherige separate Bodenprüfung entfällt. Pre-Dump ins Fahrzeug lohnt sich vor allem bei Abfahrt vor der PV-Spitze; bleibt das Fahrzeug angeschlossen, entstehen zusätzliche Umwandlungsverluste.
- **Markt-Netzladen und Halten** (bei eingeschaltetem „Speicher-Netzladen“ bzw. „Speicher halten“, beide ab Werk aus): E3DC-Control lädt zunächst bis zu ein Drittel des anfänglichen Energiebedarfs mit voller zulässiger Leistung und hält danach den Speicher, während PV frei lädt. Den Rest lädt der Hauptblock so spät wie möglich mit bis zu 30 Minuten Zielpuffer (bei Fenstern unter einer Stunde die halbe Fensterdauer) und zehn Minuten Hochlaufreserve; ein engerer Anschlussrahmen zieht den Start vor. Vorschau und Regler verwenden dieselbe Berechnung des spätesten Starts. Die bisherige gleichmäßige Kleinladerate entfällt. Ein Fenster lädt nur den Bedarf bis zur nächsten bekannten, innerhalb der eingestellten Preistoleranz mindestens so günstigen Lademöglichkeit; ein späteres Fenster zählt dabei mit seiner Ladefähigkeit. Bisher erschien abends ein deutlich größerer Nachladeauftrag, der erst zu Fensterbeginn auf die benötigte Menge schrumpfte. Eine eingebundene Klimaanlage zählt im Netzladebedarf und beim Halten genau einmal mit. Der Wechsel des Preisplans an der Viertelstundengrenze hebt eine Entladesperre nicht mehr für einige Sekunden auf.
- **Speicher bei gesperrter Wallbox-Entladung:** Ist die Speicherentladung für die Wallbox gesperrt, führt E3DC-Control die Entladegrenze für Haus und Wärmepumpe in beide Richtungen in halben Schritten nach. Lädt das Auto dabei in einem geplanten Netzladefenster aus dem Netz, gilt das auch für die Ladeleistung des Speichers aus dem PV-Überschuss. Ladeleistung, Entladegrenze und Netzbezug springen dadurch nicht mehr im Zwei-Sekunden-Takt zwischen zwei Werten; echten PV-Änderungen folgt die Ladeleistung weiterhin innerhalb von etwa 15 Sekunden.
- **Speicherplan und Ladeauftrag:** E3DC-Control verteilt die geplante Akkuladung stetig auf den PV-Überschuss, mit 50 % Reserve für Wolken. Die Ladeleistung in Speicherplan und Prognosekurve springt nicht mehr zwischen hoher und niedriger Leistung; der geplante Tageshöchststand des Akkus bleibt gleich. Ein manueller Ladeauftrag gibt den Speicher am Ladeziel frei und endet ab 95 % auch, wenn der Ladestand zehn Minuten lang nicht um mindestens einen Prozentpunkt steigt. Ein zusätzliches Haltefenster aus dem reinen Haltehorizont zeigt die Marktprognose nur bei mehr als 0,5 Wh oberhalb der Notstromreserve.
- **Experimentelle Funktionen (ab Werk aus):** Die „Notstrom-Vorhaltung“ verwendet auch bei leerem eigenen Reservefeld die wirksame Notstromreserve in der Prognose und bestätigt die prognostizierte PV-Übernahme erst nach 120 Sekunden gemessener Deckung von Haus und angenommener Ersatzlast. Der Monitor „Marktwert Solar“ berechnet einen vorläufigen Monatsmarktwert aus der Solar-Hochrechnung von Netztransparenz und den Day-Ahead-Preisen DE/LU von SMARD; fehlt ein Preis oder scheitert der Abruf, bleibt der Wert unbekannt mit Grund. Maßgeblich bleibt der amtliche Monatsmarktwert.
- **Wärmepumpe und Heizstab:** Beim Ausschalten der Automatik beendet E3DC-Control eigene Wärmeaufträge im laufenden Dienst. Ein belegter Verdichterrestlauf verlängert sich weder durch erneutes Aus noch durch eine höhere Mindestlaufzeit oder einen Dienstneustart; eigene Ausgänge gibt E3DC-Control danach mit begrenzten Rücknahmeversuchen frei. Der Heizstab hat nach Aus keinen Mindestlauf, und beim Dienstende schaltet der Heizstab-Manager nur selbst übernommene Ausgänge aus. Bei Stiebel mit Shelly-SG-Kontakt bleibt der eigene Kontakt bis zum Ende der belegten Verdichter-Mindestlaufzeit erhalten. Die Wiedereinschaltsperre (ab Werk 20 Minuten) erscheint nur dann auf Informationsstufe im Protokoll, wenn sie einen sonst freigegebenen PV-Boost-Start verzögert.
- **Messwerte und Anzeige:** Fehlende oder fehlerhafte RSCP-Kernwerte erscheinen als unbekannt mit Herkunft; gültige Nullwerte bleiben erhalten. Ohne gültige PV- oder Hausmessung stellt der Speicher kein Verbraucherbudget bereit. Fehlen gültige Kern- oder Statusdaten, endet Akku-Netzladen, und E3DC-Control gibt eigene Grenzen einmal an die Eigenregelung des E3DC zurück. Der Leistungsverlauf speichert Messzeit und gültige Einzelwerte; fehlende Werte bleiben Lücken statt Nullwerten. Die SoC-Prognose mit Marktplan verschwindet nicht mehr fälschlich mit „Marktplan veraltet“, wenn die Uhr des anzeigenden Geräts nachgeht oder die Ansicht „Prognose“ länger geöffnet ist; aufeinanderfolgende Haltefenster erscheinen als ein Block. Zeigen Prognose und Hybrid die SoC-Prognose mit Marktplan, stammen Batterie- und Netzleistung aus demselben Plan, einschließlich Halten, Nachladen und Ladeverlust; spätere Nachladefenster erscheinen mit ihrem Auftrag und laden in der Linie nur bis zu dessen Ziel, die Linie endet mit der übrigen Prognose, und eine gestrichelte Linie markiert das Planungsende. Wetterabzeichen zeigen amtliche Frostwarnungen als Winterwarnung, Gewitterwarnungen mit dem Gewittersymbol und Dauerregen als Regen; „Flut“ erscheint nur, wenn die Warnung selbst Hochwasser oder Überflutung meldet.
- **PV- und Verbrauchsprognose:** E3DC-Control ordnet Forecast.Solar, Open-Meteo und Solcast den zugehörigen Erzeugungsstunden zu; Ladekurve, Netzladeplan und Verbraucherplanung verwenden diese Zeitbasis. Nach fehlgeschlagenen Solcast-Abrufen hält E3DC-Control den vorgesehenen Abrufabstand ein. Bei nicht lesbaren Standortangaben meldet E3DC-Control „Standort nicht lesbar“ und erstellt keine Prognose mit Ersatzstandort. Installationszentrale und Config-Editor zeigen Quelle und Trainingswochentage der Verbrauchsprognose sowie fehlende oder veraltete Daten. Die optionale „PV-Prognosediagnose“ ist ab Werk ausgeschaltet.
- **Neue Speicherregelung im Vergleichsbetrieb:** E3DC-Control berechnet auf jeder Anlage parallel zur bestehenden Speicherregelung einen Vorschlag aus denselben Zykluseingängen und vergleicht ihn, ohne Gerätebefehle; die bestehende Regelung sendet weiterhin alle Befehle. Die Installationszentrale zeigt Stand, Abweichungen, Funktionsabdeckung und Laufzeit. Für Rückmeldungen die Vergleichsdateien im Diagnosepaket auswählen, wie in der Dokumentation der Installationszentrale beschrieben.
- **Diagnose und API:** Diagnosepakete pseudonymisieren IPv6-Adressen in weiteren Schreibweisen und Home-Pfade auch bei Kontonamen mit Umlauten vollständig. „Forum kompakt“ enthält zusätzlich einen bereinigten Auszug des PV-Prognose-Logs. Der häufige Liveabruf liefert nur noch die Kurzform des Marktplans; eigene API-Leser erhalten die vollständigen Reihen einschließlich Halteplan im Prognoseabruf.
- **Sicherheit:** WebPush akzeptiert nur HTTPS-Endpunkte mit auflösbarem Dienstnamen und prüft alle aufgelösten Adressen beim Speichern und vor jedem Versand gegen die gesperrten Netzbereiche.
- **Installation und Docker:** In Docker schreibt E3DC-Control den Leistungsverlauf auch ohne geöffnetes Dashboard minütlich weiter. Ein eingerichteter Host-PiGuard startet den Container nur bei einem lesbar bestätigten Hänger neu, einmal je Hängerepisode; fehlende oder nicht prüfbare Container meldet er nur. Bei Bare Metal meldet die Installationszentrale einen Dienstneustart erst nach Prozessbestätigung.

## Grenzen

- Die Sperre für den Domainzugriff ohne Web-PIN folgt erst mit der nächsten Version; bis dahin erscheint nur der Hinweis.
- Einphasig rechnet E3DC-Control nur, wenn der E3DC-Wechselrichter die Phasenzahl gültig mit 1 meldet, sonst dreiphasig. Für einphasige Speicher ohne gültig gemeldete Phasenzahl ist damit kein passender Netzladerahmen belegt.
- Die neue Speicherregelung läuft nur im Vergleichsbetrieb und steuert nichts. Der Vergleich beschreibt Entscheidungen, keine gemessene Wirkung. Die Berechnung läuft im Speicherdienst und kann dessen nächsten Zyklus verzögern.
- Bleibt der neue Preisplan an der Viertelstundengrenze länger als 20 Sekunden aus, gibt E3DC-Control den Speicher nach erreichtem Netzladeziel wie bisher frei; bei Netzladung des Autos mit Preisreserve deckt der Speicher dann wie bisher nur das Defizit von Haus und Wärmepumpe.
- Bei großem Netzladebedarf mit fast leerem Speicher kann der Hauptblock früher im günstigen Fenster beginnen als geplant, weil E3DC-Control die Ladeleistung schon während des Hochlaufs des Speichers misst; der Speicher lädt dann ebenfalls im günstigen Fenster, nur früher. Die SoC-Prognose mit Marktplan rechnet Netzladen ohne diesen Hochlauf von etwa anderthalb Minuten und die anschließende Rampe.
- Die Tarifvorschau im Config-Editor rechnet ein späteres günstiges Ladefenster noch nicht als Nachlademöglichkeit ein. Bei Tarifen mit mehreren günstigen Zeiten am Tag kann sie deshalb ein frühes Nachladen aus dem Netz zeigen, das die Regelung nicht ausführt, weil ein späteres Fenster reicht. Die Regelung selbst ist davon nicht betroffen.
- Sinkt die Hauslast bei gesperrter Wallbox-Entladung plötzlich, kann der Speicher für einige Sekunden etwas mehr entladen als das verbliebene Defizit. Fehlen die Messwerte der Wallbox, folgt die Entladegrenze ohne halbe Schritte.
- Oberhalb der Untergrenze in der PV-Kurve gilt während einer kurzen Messlücke einer externen Wallbox wie bisher keine Entladegrenze für die Wallbox.
- Läuft beim Ende des Pre-Dump-Anteils die Mindestladezeit der Wallbox noch, lädt das Fahrzeug mit Mindeststrom bis zum normalen Unterdeckungsstopp weiter. Der Akku kann dabei etwas unter das wirtschaftliche Pre-Dump-Ziel fallen, nie unter die Notstromreserve.
- Ein bereits gesendeter oder nicht bestätigter Phasenbefehl an der openWB Pro bleibt beim Wechsel auf „Beobachten“ in der Wiederherstellung.
- Im Feld geprüft auf einer Bare-Metal-Anlage mit E3DC-Speicher, E3DC-Wallbox und openWB Pro; weitere Wallbox- und Wärmepumpentypen sowie Docker in Tests bzw. einer Testumgebung.
- Die in den Release Notes zu 5.5.7 genannten Grenzen gelten weiter, soweit die Änderungen oben sie nicht ausdrücklich betreffen.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.5.8 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.5.7 nutzen und den Container neu erstellen. Anschließend Phasenwerte, „Wärmepumpe im Hauswert“, Pause, Ladepunktsperre und Not-Aus prüfen. Die hier beschriebenen Korrekturen entfallen beim Rückfall; die Einstellung „Domainzugriff ohne Web-PIN“ wirkt unter 5.5.7 nicht, und gespeicherte Geheimnisse erscheinen dort wieder als Feldwerte im Browser. Einzelheiten stehen in [doc/Rollback.md](doc/Rollback.md).

---

# E3DC-Control v5.5.7

E3DC-Control 5.5.7 ist ein Funktions- und Korrekturupdate zu 5.5.6. Die wichtigsten Änderungen betreffen Hausabsicherung, Netzladen, Wallbox-Bedienung und die Temperaturauswertung bei Dimplex.

## Vor dem Update und geändertes Verhalten

- **Während des Updates kein Fahrzeug anstecken.** Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox. Eine Box mit eigenem Stromangebot kann in dieser Zeit mit dem zuletzt gesetzten Strom laden.
- **Hausabsicherung prüfen:** Im Config-Editor unter „Wallbox & Fahrzeug“ zeigt „Hausabsicherung/SLS (A je Phase)“ den gelesenen und den wirksamen Wert. Leer verwendet den Systemwert aus dem E3DC. Ein niedrigerer eigener Wert gilt unmittelbar; ein höherer erfordert „Systemwert überschreiben“ und nach jeder Wertänderung eine neue Bestätigung. Ein Import übernimmt die Bestätigung nicht. Ohne Nutzer- und Systemwert ist Netzladen nicht möglich; reines PV-Laden bleibt mit 35 A je Phase abzüglich Reserve als Ersatzrahmen möglich. Ungültige eingetragene Grenzen müssen korrigiert werden.
- **„Sofort bis Preislimit“ beachten:** Die Betriebsart verwendet keinen Ladeplan mehr. Alte 99-Stunden-Sofortpläne werden entfernt. Ohne bestätigte Freigabe der Preissteuerung gibt es oberhalb des Preislimits auch in der einfachen Ansicht keine Netzladung. Stunden- und Zielpläne sowie bestätigte Freigaben der Preissteuerung dürfen weiterhin teurere Zeitabschnitte nutzen. Das Preislimit wird beim Verlassen des Feldes gespeichert; ein geleertes Feld behält den gespeicherten Wert.
- **Pause und Sperre:** Eine Pause an einer leeren Box bleibt bis „Fortsetzen“. Abstecken beendet sie nur, wenn E3DC-Control während der Pause ein gestecktes Fahrzeug gelesen hat. Auch die einfachen Ladepunktkarten bieten jetzt den Sperrschalter; Not-Aus lässt sich weiterhin nur in der erweiterten Ansicht aufheben.
- **E3DC-Wallbox in „Beobachten“:** Beim bewussten Wechsel oder Fortsetzen einer eigenen Pause übergibt E3DC-Control einmalig Betriebsart und Maximalstrom, begrenzt auf Hausabsicherung abzüglich Reserve. Ohne gültige Absicherung entfällt die Übergabe. Unter „Wallbox & Fahrzeug“ bietet „Betriebsart für Beobachten wählen“ gemeinsam für alle E3DC-Wallboxen „Sonnenmodus“ und „Mischmodus“. Werkseinstellung ist Sonnenmodus; ohne Überschuss kann die Ladung enden. Mischmodus kann je nach E3DC-Einstellung auch Netz und Hausakku nutzen. Eine geänderte Auswahl wirkt erst beim nächsten bewussten Wechsel oder Fortsetzen.
- **Dimplex-Temperaturen prüfen:** Die automatische Auswertung der Datenpunktliste verwendet jetzt Zehntelgrad für Außen- und Warmwassertemperatur. Das korrigiert unter anderem zehnfach zu hohe Außentemperaturen zwischen −6 und +10 °C und die davon beeinflusste Sommer-/Winter-Erkennung. Liefert die Anlage ganze Grad, im Config-Editor bei Dimplex im Feld „Temp.-Skalierung“ 1 eintragen. Eigene Register ab 5000 behalten die bisherige automatische Werterkennung.
- **Docker:** Der Host-Helfer benötigt Docker Compose ab 2.17 und lehnt fehlende Funktionen vor Änderungen am laufenden Container ab. Bei älterer Version zuerst Docker Compose aktualisieren.

## Änderungen

- **Wallboxen:** go-e kann nach einer Wolke mit dem passenden einphasigen Startbedarf wieder anlaufen. openWB versucht Stopps auch während einer Befehlspause und meldet fehlende Ladepunkte eindeutig. An der openWB Pro lässt sich „Sofort bis Preislimit“ ohne Fahrzeug speichern; der Startknopf löst eigene Stopps wegen zu wenig Ladeleistung oder beendeter Akkustützung. Die Sperre nach einem Phasenwechsel beträgt fest 480 Sekunden; „Pro Phasen-Cooldown (s)“ entfällt. Die Scheinleistung erscheint nur bei vollständigen Messungen der aktiven Phasen.
- **Notstromreserve:** Freigegebenes Wallbox-Netzladen bleibt an der Reserve möglich; die zusätzliche Stoppregel aus 5.5.6 bei mehr als 100 W Akkuentladung entfällt. Die Akkuentladung bleibt durch den Speicher begrenzt. „Warmwasser sofort“ und manueller Wärmepumpen-Boost dürfen aus dem Netz laufen, solange Mindest-Ladestand, Sicherheitsabschaltung und Hausanschluss es erlauben. Bei iDM, Dimplex und SG-Ready bleibt die Mindestlaufzeit eines laufenden Verdichters erhalten, wenn ein Auftrag endet; PV-Aufträge enden an der Reserve.
- **Speicher und Preise:** Eine gültige Entladesperre für spätere teure Stunden gilt auch beim Wallbox-Entladungsschutz. Die Hauslast ohne Wallbox verwendet die Einzelmessungen externer Ladepunkte; E3DC-Wallboxen werden nicht doppelt abgezogen. Die Netzladeplanung arbeitet mit den bekannten Preisen, ohne auf Preise bis zum Ende eines späteren Bedarfs zu warten. Unbekannte Preise begründen keinen zusätzlichen Kauf. „Komfort“ lädt bis zum Ziel, auch bei viel erwarteter PV am Folgetag. Die Ladezustandsprognose folgt dem geplanten Nachladen der Speicherregelung; sanfte Laderaten verfälschen den gelernten Leistungswert nicht mehr nach unten.
- **Prognose und Wärmepumpe:** Veraltete Prognosequellen entfallen aus der Gewichtung, solange frische Quellen vorhanden sind; ein Fehlabruf wird bis zu zwei planmäßige Abrufabstände überbrückt. Ohne frische Quelle bleibt die Prognose veraltet. Für das Wärmepumpen-Energiekonto genügt nach Neustart eine plausible Systemuhr, auch in Docker; ein bestimmter Zeitdienst ist nicht nötig. Ungenutzte Zusatzangaben im Speicherplan blockieren die Prognoseauswertung nicht mehr.
- **Tarifvorschau und Ladekurve:** Börsentarife werden ab der nächsten Viertelstunde bis zum Ende der zusammenhängend bekannten Preise berechnet, gegebenenfalls kürzer bei früher endender eigener Prognose. Die Vorschau nennt Zeitraum und Stundenzahl, vermeidet doppelte Hinweise, erklärt Datenfehler und verwendet die Farben des Energieflusses. Vor dem Abruf der morgigen Preise reicht sie höchstens bis Mitternacht; unter zwei Stunden entsteht keine Vorschau. Die Berechnung beginnt erst beim Öffnen von „Tarif & Strompreise“. In der Ladekurve stehen die Werte eines Zeitpunkts jetzt unter dem Diagramm, Nachlade- und Haltefenster sind deutlich besser zu sehen.
- **Anzeige und Statistik:** Lesbarere Statustexte in der hellen Ansicht, Dezimalkomma beim Preislimit und umbrochene mobile Speicherhinweise. Der Config-Editor erklärt Zwischenziele oberhalb des Tagesziels und schlägt bei mindestens 5 % abweichender Speicherkapazität den nutzbaren Gerätewert vor. Wirkungslose alte Kurveneinstellungen entfallen. Langzeitansicht und Telegram trennen vollständig archivierte Messwallbox-Verbräuche vom Haus; unvollständige Tage behalten die alte Aufteilung. Wochenberichte berücksichtigen beide Wallboxen. Die PV-Prognosediagnose steht nur noch in der Installationszentrale.
- **Diagnose und Hilfe:** Hinweise auf abweichende Netz- und Phasenwerte erst nach fünf Minuten durchgehender Abweichung; ausführlichere Wallbox-Befehlsdiagnose; unbekannte Wechselrichtertemperatur statt 0 °C; zuverlässige Umlaute in Protokollen. Diagnosepakete enthalten bereinigte Auszüge großer Pläne und zusätzliche Anonymisierung der PV-Flächen. Neue Hilfe zum E3DC-Energiesparen und eine Anleitung zum Hardwareumzug.
- **Oberfläche und Docker:** Ausgabe von Seitennamen und Fahrzeugdaten abgesichert. Empfehlung: Im Config-Editor „Web-PIN“ setzen; ohne PIN ist die Oberfläche für Geräte im Heimnetz offen. Live- und Prognosedaten werden bei Unterstützung komprimiert übertragen; der mobile Liveabruf pausiert während der Konfiguration. Alte Apache-Prozessmarkierungen und Fehler der Protokollrotation führen nicht mehr zu den bisherigen Containerabbrüchen. Die Watchdog-Installation behandelt eindeutig fremde Dienstmeldungen als Hinweis.

## Grenzen

- Bei einer kurz nicht lesbaren Preisplanung kann eine bestehende Entladesperre im Wallbox-Entladungsschutz entfallen, bis wieder ein gültiger Plan vorliegt. Beim Beginn eines Netzladefensters kann die Wallbox erst im folgenden Regeltakt auf den geänderten Hausanschlussrahmen reagieren.
- Bei unbekanntem Ladepunkttyp oder ungültiger externer Leistungsmessung bleibt dessen Last im Hausverbrauch. Der Hausakku kann diese Last dann auch unterhalb der für Wallboxen eingestellten Akku-Untergrenze versorgen. Ein Pendeln der Akkugrenzen ist mit diesem Update nicht allgemein als behoben belegt.
- Lädt das Fahrzeug aus dem Netz, während der Hausakku noch PV aufnehmen darf, kann die Akku-Ladeleistung in kurzen Abständen deutlich schwanken. Die Energiebilanz ändert das nicht. Das Verhalten bestand schon in 5.5.6 und wird in einer späteren Version beruhigt.
- Ohne eigene Wärmepumpen-Leistungsmessung berücksichtigt deren Sicherheitsabschaltung den gesamten Netzbezug abzüglich 200 W. An der Notstromreserve kann dadurch bereits übliche Hauslast einen Nutzerauftrag nach 30 Sekunden beenden. Bei Luxtronik kann nach Nutzer-Aus eine laufende Mindestlaufzeit das Ende des Verdichterlaufs verzögern; eine Korrektur des gesamten Verhaltens von „Automatik aus“ ist nicht enthalten.
- Die experimentelle zentrale Aufteilung des PV-Überschusses bleibt standardmäßig aus. Nimmt ein Fahrzeug ihr Ladeangebot nicht an, endet es nicht von selbst und kann die Speicherladung weiter begrenzen.
- Die openWB Pro erhält beim Start weiterhin keinen automatischen Weckimpuls. E3DC-Control hält das Stromangebot; das Fahrzeug muss es annehmen. Die entsprechenden Einstellungen sind als derzeit wirkungslos gekennzeichnet.
- Bei Lastsprüngen und bei der Übernahme einer bereits laufenden Ladung kann die Stromgrenze am Hausanschluss für einen Regeltakt überschritten werden. Eine Sperre aus der E3DC-App wird in „Beobachten“ nicht aufgehoben.
- Wird ein Phasenwechsel dauerhaft nicht ausgeführt, kann das den regulären Stopp bei Unterdeckung verzögern. Bleibt die Quittung eines Phasenwechsels aus, kann der Befehl ein zweites Mal gesendet werden.
- Der Mischmodus bei der Rückgabe an E3DC-Wallboxen und die Dimplex-Korrektur sind noch nicht auf allen Geräten im Betrieb bestätigt. Enge Ansichten können weiterhin Überlappungen im Energiefluss zeigen.

## Updatehinweise

- **Bare Metal:** Über „System Update“ aktualisieren und anschließend die Seite neu laden. Die Zwischenspeicherung des Updatehinweises ist auf 30 Minuten verkürzt.
- **Docker:** Den bestehenden Updateweg verwenden. Einen festen Versionsstand bei Veröffentlichung bewusst auf 5.5.7 ändern; eine reine Image-Aktualisierung ohne Neuerstellen des Containers aktiviert die neue Version nicht.
- **Von älteren Versionen:** Die Updatehinweise der übersprungenen Versionen gelten weiter.

## Rückfall

Auf Bare Metal das beim Update angelegte verifizierte Backup verwenden. Bei Docker den bestehenden Updateweg mit der vorherigen Version 5.5.6 nutzen und den Container neu erstellen. Anschließend Hausabsicherung, Pause, Ladepunktsperre und Not-Aus prüfen. Die hier beschriebenen Korrekturen entfallen beim Rückfall. Einzelheiten stehen in [doc/Rollback.md](doc/Rollback.md).

---

# E3DC-Control v5.5.6

E3DC-Control 5.5.6 ist ein Funktions- und Korrekturupdate zu 5.5.5c. Alle geregelten Wallboxen nutzen einen gemeinsamen, einfacheren Regelkern: Start nach 60 Sekunden ausreichendem Anteil, Stopp nach drei Minuten Unterdeckung, Abstieg auf eine Phase schon nach 60 Sekunden. Der Hausanschluss je Phase folgt den Phasenwerten des E3DC-Leistungsmessers. Pause, Not-Aus und Ladepunktsperre stoppen sofort und bleiben über Neustarts erhalten. Netzladen im Marktfenster behält Vorrang, und die Wärmepumpe wartet nach einem Neustart nicht mehr pauschal 24 Stunden. Der E3DC-WebSocket-Dienst ist entfernt.

## Änderungen

- **Wallbox-Regelkern:**
  - Jeder konfigurierte, nicht deaktivierte Ladepunkt nutzt denselben Regelkern; die Betriebsart bleibt je Ladepunkt wählbar. Der Strom folgt im 10-Sekunden-Takt direkt dem zugeteilten Anteil mit 1 A Totband; die Anhebungstreppe entfällt.
  - Eine PV- oder Akkuladung startet nach 60 Sekunden ausreichendem Anteil, eine freigegebene Netzquelle sofort. Startet das Fahrzeug nicht, nennt der Entscheidungssatz das nach spätestens 30 Sekunden; ein späterer Ladebeginn wird übernommen.
  - Bei Unterdeckung hält die Ladung den Mindeststrom und endet nach drei Minuten Unterdeckung und mindestens fünf Minuten Ladezeit, auch wenn die Akkustützung endet. Die zusätzliche Wiederanlaufsperre entfällt.
  - Phasen: Aufstieg nach 60 Sekunden Deckung des dreiphasigen Mindeststroms, Abstieg nach 60 Sekunden Unterdeckung, danach mindestens 480 Sekunden Sperre. Die Felder „Beharrung 3p→1p (s)“, „Vorlauf 1p→3p (s)“, „Export-Wh 1p→3p (Wh)“, „Symmetrie-Klausel 1p→3p“ und „Phasen-Halt (s)“ entfallen.
  - Das Wolken-Kontingent in „PV-Kurve ruhig“ gilt für die ganze Ladeepisode und bleibt beim Phasenwechsel erhalten.
  - Die Netzbremse begrenzt nach zwei Regeltakten über 300 W Netzbezug bis zum Mindeststrom; Einschwingfrist, 2-A-Anhebung und Grid-Wächter entfallen.
  - Bleibt das Budget des Speicherreglers gesperrt, stoppt die Ladung nach der 300-Sekunden-Datenfrist, statt unbefristet mit Mindeststrom weiterzulaufen; liefert der Speicherregler 45 Sekunden lang kein neues Budget, endet eine PV- oder Akkuladung bereits dann.
  - „Akku bis Abfahrt“ lädt an der Hausakku-Untergrenze mit ausreichendem PV-Anteil weiter. „Nach dem Abstecken: Schneller Start (6 A)“ an der openWB Pro hält 6 A nur bereit, solange ein Start gerade erlaubt ist.
- **Hausanschluss je Phase:**
  - Maßgeblich sind die frischen Phasenwerte des E3DC-Leistungsmessers; „Reserve für übrige Hausverbraucher (A)“ begrenzt nur die Summe der Wallboxströme.
  - Ohne eingetragene Netzphase einer ein- oder zweiphasigen Wallbox rechnet E3DC-Control mit Sicherheitsabstand auf allen Phasen; der Hinweis nennt das Feld „WB1 lokale L1 liegt auf Netzphase“ bzw. „WB2 lokale L1 liegt auf Netzphase“.
  - Ohne gültige Phasenwerte gibt es keinen neuen Start; eine laufende Ladung hält den Mindeststrom bis zum Ende der Datenfrist. Eine Abweichung zwischen Netzwert und Zählersumme ist nur ein Hinweis.
- **Pause, Not-Aus und Ladepunktsperre:**
  - Alle drei beenden eine laufende Ladung sofort mit quittiertem Stopp, auch in „Beobachten“, und bleiben nach Dienst- und Rechnerneustart sowie Containerstart bestehen.
  - Sperre und Not-Aus lassen sich nur über den Schalter mit dem Power-Symbol in der erweiterten Ansicht der Seite „Wallbox“ aufheben; ein Sofortstart wird dann abgelehnt.
  - Native E3DC-Wallboxen erhalten Stoppflanken anhand ihres Abbruchbits; reagiert die Box nicht, meldet die Anzeige „Box reagiert nicht auf den Stopp“.
- **Wallbox nur per MQTT messen:** Eine gemessene, aber nicht gesteuerte Wallbox erscheint in Übersicht, Verlauf, Tagesstatistik und Kosten getrennt vom Hausverbrauch; Prognose und Regelung bleiben unverändert.
- **Speicher und Preissteuerung:**
  - Markt-Netzladen behält Vorrang vor dem Entladungsschutz für die Wallbox. Netzladen verteilt sich gleichmäßig über die günstigen Fenster, mit Ziel etwa 30 Minuten vor Fensterende und gelernter Ladeleistung je Ladezustand.
  - Halten rechnet nachweisbares günstiges Nachladen an. Unterbrechungen der Planquelle werden höchstens 20 Sekunden überbrückt.
  - Die Preisplanung bewertet die Frische der Livewerte zum Lesezeitpunkt; langsame Geräte mit großem Archiv verlieren dadurch keine Netzladefenster mehr mit „Livewerte nicht nutzbar“.
  - Ist das Reservefeld („Hausreserve (%)“ bzw. „Fallback-Reserve (%)“) leer oder 0 und bildet die frisch gelesene Gerätereserve den wirksamen Boden, hält der E3DC die Notstromreserve selbst; eigene Entladebefehle bleiben an der Reserve gesperrt. Ein eingetragener Wert gilt weiter.
  - Beim geordneten Dienstende gibt der Speicherregler seine flüchtigen Akkugrenzen unter sicheren Bedingungen einmal frei. Nach einem Notfall-Stillsetzen nennt der Watchdog-Hinweis die aktiven Akkugrenzen.
  - Die experimentelle Notstrom-Vorhaltung hält bei offener PV-Fläche und bekanntem Zusatzwechselrichter die volle Energie, bis alle Flächen zugeordnet sind.
- **Wärmepumpe:**
  - Die pauschale 24-Stunden-Sperre des PV-Boosts nach einem Neustart entfällt; ohne vertrauenswürdiges Konto gelten Akku- und Netzkontingente als verbraucht, reiner PV-Boost ist sofort möglich.
  - Bei direkt angesteuerten Wärmepumpen (SG-Ready über Shelly oder Stiebel ISG, iDM, Dimplex) endet die Anforderung bei Aus sofort; ein laufender Verdichter behält seine Mindestlaufzeit.
- **Anzeige:** Der Entscheidungssatz steht auf der Seite „Wallbox“; die Entscheidungsansicht nennt Kernsatz, Kernbudget, Phasen und einen vorbereiteten Phasenwechsel. Die Cloud-SoC-Frist folgt dem Abfrage-Intervall. Das Preislimit speichert in der erweiterten Ansicht automatisch. Die Tarifvorschau unter „Tarif & Strompreise“ rechnet einen Beispieltag mit Leistungs- und Ladezustandsverlauf und vergleicht die Kosten von „nur PV“, „nur halten“ sowie „halten und nachladen“; die Datenbasis ist wählbar. Die Konfigurationsprüfung nennt den Ort im Config-Editor. Die Fußzeile zeigt keinen veralteten Git-Hash mehr.
- **Statistik und Telegram:** Die Minutenhistorie wird stündlich gesichert. Fehlende Werte erscheinen als unbekannt statt 0; der Tagesbericht enthält Wallbox 2.
- **Installation und Docker:** Der E3DC-WebSocket-Dienst ist entfernt; das Update entfernt Dienst und Apache-Weiterleitung `/ws` erst nach bestätigtem Start der neuen Version. Livewerte kommen im 2-Sekunden-Takt.

## Grenzen

- Eine Pause an einer Wallbox ohne gestecktes Fahrzeug wird sofort wieder aufgehoben. Für „nicht laden“ ohne Fahrzeug die Ladepunktsperre verwenden.
- Entfällt die Akkustützung genau in einem kurzen Datenhalt oder in der Erholung danach, läuft die Box bis zu deren Ende mit dem bisherigen Strom weiter und folgt dann mit Mindeststrom der Unterdeckungsregel, statt sofort zu stoppen. Nach einem Dienststopp mit Aussetzer kurz davor und langer Ausfallzeit, etwa bei einem Update, kann die erste Ladung sofort durch die Datenfrist stoppen.
- Bis 5.5.7 gilt auf Anlagen ohne bestätigte Zeitsynchronisation nach einem Neustart bis zu 24 Stunden nur reiner PV-Boost ohne Akku- oder Netzüberbrückung.
- Steigt eine andere Last sprunghaft, kann der Strom je Phase für einen Regeltakt über dem eingestellten Hausanschluss liegen. Falsche, aber gültige Zählerwerte oder eine falsch eingetragene Netzphase können zu einer dauerhaften Überschreitung führen.
- Eine in der E3DC-App gesetzte Sperre einer nativen E3DC-Wallbox hebt E3DC-Control nicht auf; nach Not-Aus folgt in „Beobachten“ keine automatische Freigabe.
- Wird ein beim Halten eingeplantes Nachladen nicht ausgeführt, kann in teuren Stunden Netzbezug entstehen.
- Die neue Wallbox-Regelung ersetzt keinen Feldnachweis der konkreten Geräte und Fahrzeuge. Bei unerwartetem Verhalten ein Diagnosepaket aus der Installationszentrale beifügen.

## Updatehinweise

- **Bare Metal:** Wie gewohnt über „System Update“ aktualisieren und anschließend die Seite neu laden. Der WebSocket-Dienst wird erst nach bestätigtem Start der neuen Version entfernt.
- **Docker:** Mit eingerichtetem Watchtower über „System Update“, sonst im bestehenden Compose-Ordner auf dem Host mit `sudo docker compose pull` und `sudo docker compose up -d` aktualisieren. Ein fester Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.5.6` geändert.
- **WebSocket-Nutzer:** Eigene Anwendungen, die den E3DC-WebSocket-Dienst genutzt haben, vor dem Update auf die MQTT-Topics des MQTT-Hubs umstellen.
- **Netzphase eintragen:** Bei ein- oder zweiphasig ladenden Wallboxen „WB1 lokale L1 liegt auf Netzphase“ bzw. „WB2 lokale L1 liegt auf Netzphase“ unter „Wallbox & Fahrzeug“ eintragen; sonst rechnet E3DC-Control mit Sicherheitsabstand.
- **Keine Phasenwerte:** Meldet die Seite „Wallbox“ „Keine Phasenwerte vom E3DC-Leistungsmesser“, starten keine neuen Ladungen. Dann unter „E3DC System-Verbindung“ das Feld „Wurzelzähler / PM-Index“ (0 = automatische Suche) prüfen.
- **Entfallene Phasenfelder:** Gespeicherte Werte bleiben in der Konfiguration erhalten, werden aber nicht mehr ausgewertet. Eine Konfigurationsänderung ist nicht nötig.
- **Von 5.5.5b oder älter:** Das Update führt direkt auf 5.5.6; die Updatehinweise von 5.5.5c, 5.5.5b und 5.5.5a gelten weiter, bei Bare Metal auch das Systemupdate für PHP.

## Rückfall

Rückfall auf 5.5.5c: Docker in `.env` `E3DC_IMAGE_TAG=v5.5.5c` setzen und `sudo docker compose up -d` ausführen. Auf Bare Metal ist das beim Update angelegte verifizierte Backup der Rückweg; es stellt auch den WebSocket-Dienst von 5.5.5c wieder her. Bei Docker entfernt 5.5.5c beim Start gespeicherte Pausen und Ladepunktsperren aus der Konfiguration; danach Pause, Sperre und Not-Aus auf der Seite „Wallbox“ prüfen und bei Bedarf neu setzen. Einzelheiten stehen in der [Rückfall-Dokumentation](doc/Rollback.md), Abschnitt „Rückfall von 5.5.6 auf 5.5.5c“.

---

# E3DC-Control v5.5.5c

E3DC-Control 5.5.5c ist ein Sicherheitsupdate auf Basis von 5.5.5b. Das Docker-Image enthält PHP mit den Korrekturen für die kritischen Lücken CVE-2026-109618 und CVE-2026-109619 („PHP2Shell“). Die Funktionen sind gegenüber 5.5.5b unverändert.

## Änderungen

- **Docker-Image mit PHP 8.2.35:** Die Lücken erlaubten einem Angreifer ohne Anmeldung, Programmcode auf dem Webserver auszuführen. Das Image von 5.5.5b enthält noch PHP 8.2.34.
- **Feste Python-Bibliotheken im Image:** Die Bibliotheken sind auf die Versionen von 5.5.5b festgelegt, damit ein Neubau des Images nur die Sicherheitsupdates des Betriebssystems übernimmt.

## Hinweise

- **Installation direkt auf dem Raspberry Pi:** PHP stammt hier aus dem Betriebssystem. Die Lücken schließt ein Systemupdate mit `sudo apt update` und `sudo apt upgrade`, danach `sudo systemctl restart apache2`. Behoben sind sie ab PHP 8.4.27 (Debian 13) bzw. 8.2.35 (Debian 12); `php -v` zeigt die Version. Meldet apt „dpkg was interrupted“, vorher `sudo dpkg --configure -a` ausführen.
- **Weboberfläche nicht ungeschützt ins Internet:** Für den Zugriff von unterwegs ein VPN nutzen und keine Portfreigabe im Router einrichten.

## Updatehinweise

- **Docker:** Mit eingerichtetem Watchtower über „System Update“, sonst im bestehenden Compose-Ordner auf dem Host mit `sudo docker compose pull` und `sudo docker compose up -d` aktualisieren. Ein fester Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.5.5c` geändert.
- **Bare Metal:** Wie gewohnt über „System Update“; zusätzlich das Systemupdate wie oben beschrieben.
- **Von 5.5.5a oder älter:** Das Update führt direkt auf 5.5.5c; die Updatehinweise von 5.5.5b und 5.5.5a gelten weiter.

## Rückfall

Rückfall auf 5.5.5b: Docker in `.env` `E3DC_IMAGE_TAG=v5.5.5b` setzen und `sudo docker compose up -d` ausführen; das Image von 5.5.5b enthält jedoch das verwundbare PHP. Auf Bare Metal ist das beim Update angelegte verifizierte Backup der Rückweg. Einzelheiten stehen in der [Rückfall-Dokumentation](doc/Rollback.md), Abschnitt „Rückfall von 5.5.5c auf 5.5.5b“.

---

# E3DC-Control v5.5.5b

E3DC-Control 5.5.5b ist ein Korrekturupdate auf Basis von 5.5.5a. Wärmepumpe und Heizstab erhalten bei unbekanntem Ladezustand des Hausakkus keine neuen Freigaben mehr, eine laufende Wärmepumpe behält dabei ihre Mindestlaufzeit. Für die E3/DC Multi Connect II lässt sich das Modell auswählen, damit nur noch die Wallbox die Phasen umschaltet. Ohne eigenen Standort nutzt die PV-Prognose eine neutrale Vorgabe.

## Änderungen

- **Wärmepumpe und Heizstab bei unbekanntem Ladezustand:**
  - Fehlende, beschädigte oder veraltete Livedaten sowie fehlende, ungültige oder unplausible Werte geben im automatischen Regelpfad des Heizstab-Managers keine neuen Starts, Leistungs-, Boost-, Markt- oder Vorab-Entladefreigaben. Bisher galt ein fehlender Wert als 0 %; bei „Mindest-SOC (%)“ = 0 konnte daraus eine Freigabe entstehen. Gültige 0 % bleiben ein Messwert.
  - Eine von E3DC-Control eingeschaltete Wärmepumpe am Shelly-Pro3EM-Relais läuft ihre Mindestlaufzeit zu Ende und erhält danach einen Aus-Auftrag, statt sofort abgeschaltet zu werden. Kehrt vorher ein gültiger Wert zurück, gelten die normalen Regeln; nach bestätigtem Aus gilt die Wiedereinschaltsperre.
  - Der Laufzeitbeleg bleibt über Dienstneustarts erhalten. Nach einem Neustart des Rechners beginnen Mindestlaufzeit und Wiedereinschaltsperre konservativ mit voller Dauer; ein Start kann sich dadurch verzögern.
  - Ein unabhängiger, automatisch geregelter Heizstab (ELWA, generisch per Modbus, Shelly) wird bei unbekanntem Ladezustand zurückgenommen; fremde Ausgänge und der manuelle Vollgasauftrag sind nicht betroffen.
- **E3/DC Multi Connect II:**
  - Neues Feld „Modell“ bei „Wallbox 1 Modell / API“ beziehungsweise „Wallbox 2 Modell / API“ = „E3/DC Multi Connect I/II“, Auswahl „nicht festgelegt“ (Standard, bisheriges Verhalten), „Multi Connect I“ oder „Multi Connect II“.
  - Mit „Multi Connect II“ schaltet im Sonnenmodus nur die Wallbox die Phasen; die eigene 6-A-Phasenerkennung von E3DC-Control läuft dann nicht mehr parallel.
  - Eine geänderte Modellwahl übernimmt der Wallbox-Manager mit einem einmaligen automatischen Neustart, wie bei einem Wechsel des Wallbox-Typs; im Docker-Betrieb startet dabei der Container einmal neu.
- **PV-Prognose:** Ohne eigenen Breiten- und Längengrad unter „Standort & PV-Prognose“ gilt eine neutrale Vorgabe (Mitte Deutschlands). Die Konfigurationsprüfung empfiehlt dann, den eigenen Standort einzutragen; sie blockiert nichts. Gespeicherte eigene Werte bleiben unverändert.

## Hinweise

- **Update:** Von 5.5.5a ist keine Konfigurationsänderung nötig. Wer eine Multi Connect II betreibt, wählt nach dem Update im Config-Editor im Feld „Modell“ „Multi Connect II“. Wer bisher keinen eigenen Standort eingetragen hat, trägt ihn unter „Standort & PV-Prognose“ nach, sonst gilt die Prognose für die neutrale Vorgabe.
- **Nachweisgrenze:** Die Änderungen sind mit Simulationen, Gerätemodellen und Regressionstests geprüft. Ein Praxisnachweis auf mehreren Anlagen liegt noch nicht vor; die Multi Connect II ist noch auf keiner realen Anlage erprobt.
- **Bekannte Grenzen der Wallbox-Regelung:** Die in 5.5.5a beschriebenen Grenzen bestehen weiter.
- **WebSocket-Dienst:** Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt. Für externe Smart-Home-Anbindungen steht der MQTT-Hub mit den dokumentierten Topics zur Verfügung; das Webportal nutzt weiterhin HTTP-Abfragen.

## Updatehinweise

- **Bare Metal:** Wie gewohnt über „System Update“ aktualisieren und anschließend die Seite neu laden.
- **Docker:** Mit eingerichtetem Watchtower über „System Update“, sonst im bestehenden Compose-Ordner auf dem Host mit `sudo docker compose pull` und `sudo docker compose up -d` aktualisieren. Ein fester Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.5.5b` geändert.
- **Von 5.5.5 oder älter:** Das Update führt direkt auf 5.5.5b; die Updatehinweise von 5.5.5a und 5.5.5 gelten weiter.

## Rückfall

Rückfall auf 5.5.5a: Docker in `.env` `E3DC_IMAGE_TAG=v5.5.5a` setzen und `sudo docker compose up -d` ausführen; auf Bare Metal ist das beim Update angelegte verifizierte Backup der Rückweg. Einzelheiten stehen in der [Rückfall-Dokumentation](doc/Rollback.md), Abschnitt „Rückfall von 5.5.5b auf 5.5.5a“. Unter 5.5.5a entfallen die oben genannten Korrekturen wieder.

---

# E3DC-Control v5.5.5a

E3DC-Control 5.5.5a ist ein Korrekturupdate „Hardwareschutz“ auf Basis von 5.5.5. Es verfeinert die Stromregelung der Wallbox, behebt ein Start-Stopp-Flattern bei der experimentellen zentralen PV-Aufteilung, sichert nativ angebundene E3DC-Wallboxen gegen einen nicht ankommenden Schutzstopp, einen Regelabbruch und einen verlorenen Phasenwechsel-Schutz nach Neustart und ergänzt Schutzfälle im Speicherregler und im Energy Manager der Wärmepumpe. Neue Einstellungen, Dienste oder Dateiformate gibt es nicht.

## Änderungen

- **Wallbox, Stromregelung:**
  - Die gewählte Schrittweite („WB1 Strom-Schritt“ / „WB2 Strom-Schritt“ unter „Wallbox & Fahrzeug“ → „Ladepunkte: Ströme und Phasen (optional)“, Auswahl „1 A“, „0,5 A“, „0,1 A“) bleibt bis zum Strombefehl erhalten. Sicherheitsgrenzen werden immer abgerundet.
  - Eine laufende Ladung erreicht den freigegebenen Zielstrom nach mindestens 45 Sekunden kohärenter Deckung und bestätigten Messzyklen ohne weitere 2-A-Treppe. Absenkungen warten nicht auf diese Bestätigung; Watt-, Hausanschluss- und Phasengrenzen bleiben bindend.
  - Kurze ungültige Wallbox-Messproben (höchstens 15 Sekunden) setzen die laufende Bestätigung einer Anhebung nicht zurück. Dabei wird weder ein Strombefehl gesendet noch ein ungültiger Wert übernommen.
  - Die Ladeleistung einer externen Wallbox (zum Beispiel go-e) wird nicht ein zweites Mal vom Budget abgezogen; ein Pendeln des Sollstroms nach einem Lastsprung entfällt.
- **Wallbox, einphasiger Wiederanlauf:** Bei umschaltfähigen Wallboxen wird die einphasige Fortsetzung geprüft, wenn der Anteil für das dreiphasige Mindestangebot nicht reicht. Die Sperre von mindestens 480 Sekunden nach einem Phasenwechsel der openWB Pro und die 600-Sekunden-Prognosebeobachtung vor dem Abstieg bleiben unverändert. Der Hilfetext zu „Beharrung 3p→1p (s)“ erklärt diese Verlängerung jetzt.
- **Zentrale PV-Aufteilung (experimentell, standardmäßig aus):** Nur bei eingeschalteter Option wirkt die Korrektur. Eine Wallbox im Modus „PV-Kurve ruhig“ startete teils für wenige Sekunden und wurde sofort wieder gestoppt, im Abstand von wenigen Minuten wiederholt. E3DC-Control rechnet die Aufteilung jetzt bereits bei gestecktem Fahrzeug; der Akku wird nur bei Ladung, bestätigtem Start oder ausreichendem Kandidaten zusätzlich begrenzt. Der Prognosestopp läuft bei aktivem Rahmen über das begrenzte Energiekonto; Schutzstopps bleiben sofort wirksam. Einstellung: „Speicher & Konfiguration“ → „Experimentelle Speicherregelung“ → „Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“, Auswahl „Aus (Standard)“ oder „Ein“.
- **Native E3DC-Wallbox:**
  - Ein Schutzstopp (zum Beispiel wegen der Untergrenze „wbminSoC“) erreicht jetzt auch eine Box, die nach einer Freigabe selbständig mit hohem Strom zu laden beginnt. Zuvor konnte er beim ersten Versuch herabgestuft werden und danach verloren gehen, sodass das Fahrzeug ohne PV aus dem Akku weiterlud. Der Stopp bleibt jetzt vorgemerkt und wird gesendet, sobald ein frischer Status (höchstens 15 Sekunden) eine laufende Ladung belegt; bleibt die Wirkung aus, folgt er nach 30 Sekunden einmal erneut. Eine Box ohne belegte Ladung erhält keinen Stoppbefehl, weil dieser die Box umschaltet. Der Fehler bestand bereits in 5.5.5.
  - Ein unbekannter rückgemeldeter Stromdeckel bricht den Regelzyklus nicht mehr ab und erteilt keine Startfreigabe.
  - Die Sperre nach einem Phasenwechsel (mindestens 480 Sekunden) bleibt nach einem Dienst- oder Rechnerneustart erhalten.
  - Die Sitzungsenergie wird aus der gemeldeten Ladeleistung gebildet, wenn der Gerätezähler fehlt oder bei Leistung 0 meldet. Sie wird neustartfest gesichert, für beide Ladepunkte im Dashboard angezeigt und vom Ladeziel „Lademenge“ („Wallbox & Fahrzeug“ → „Fahrzeug und Ladeziel“ → „Ladeziel festlegen als“ → „Lademenge“) sowie der Fahrzeug-SoC-Schätzung genutzt. Messlücken bleiben als Untergrenze gekennzeichnet.
- **Speicherregler:**
  - Der Halt eines geschützten Entlade- oder Lademodus bei ungültigen Messwerten endet nach der Haltefrist (Standard 20 Sekunden) ab dem letzten gültigen Messzeitpunkt und verlängert sich nicht mehr bei jedem Folgewert; ein Uhrrücksprung verlängert ihn nicht.
  - Ein gemeldeter Inselbetrieb (Code 1 oder 4) hat auch bei einem unplausiblen Messwert Vorrang; gerundete oder nicht ganzzahlige Werte zählen nicht.
- **Wärmepumpe (Energy Manager):** Automatische Starts (PV-Überschuss, Preis/Markt, Vorab-Entladung, Erneuerung eines positiven Signals) beachten wie der Knopf „WW sofort“ eine fremde Sperre, also einen von außen ausgeschalteten Pause-Kontakt („EVU-Pause Shelly IP (Sperre)“) oder das Dimplex-Signal „Rot“. Unbekannte oder über 90 Sekunden alte Rücklesung hält den automatischen Start zurück. E3DC-Control nimmt ein eigenes SG-Ready-Angebot („SG-Ready Shelly IP (Boost)“) einmal zurück und schreibt den fremden Kontakt nicht; danach gelten Wiederanlaufsperre und neue PV-Qualifikation, auch nach einem Neustart des Energy Managers. Ein Pause-Kontakt ohne SG-Kontakt behält das bisherige Verhalten. Mindestlaufzeit eines laufenden Verdichters und Nutzer-Aus bleiben unverändert.
- **Diagnose:** Die Wallbox-Diagnose enthält je Ladepunkt den Block `fine_regulation` mit Dauer und Einspeisung im Zustand „drei Phasen, 0 A, einphasig gedeckt“, Freigabegrund, Phasenbeleg und Herkunft des letzten Stromausgangs.

## Hinweise

- **Update:** Von 5.5.5 ist keine Konfigurationsänderung nötig. Alle Einstellungen bleiben erhalten; es kommen keine neuen Einstellungen, Dienste oder Dateiformate hinzu.
- **Nachweisgrenze:** Die Änderungen sind mit Simulationen, Gerätemodellen und Regressionstests geprüft. Ein Praxisnachweis auf mehreren Anlagen liegt noch nicht vor.
- **Feine Stromstufen:** Eine Schrittweite unter 1 A nur wählen, wenn Wallbox und Firmware Dezimal-Ampere umsetzen.
- **Wärmepumpe:** Die Fremdsperren-Erkennung gilt für Shelly-Pausekontakte mit eingerichtetem SG-Kontakt und für Dimplex-SG. Andere Stopp-Wege der Wärmepumpe sind nicht verändert.
- **Bekannte Grenzen der Wallbox-Regelung:** Nach dem Start erhöht die Wallbox den Strom in bestätigten Schritten; bis dahin kann PV-Leistung ins Netz gehen. Bei einer kurzen Wolke kann eine Ladung in Einzelfällen stoppen und nach der Wiedereinschaltverzögerung neu starten. Die experimentelle „Zentrale PV-Aufteilung Akku/Wallbox“ (standardmäßig aus) kann die Ladegrenze des Akkus häufig wechseln und PV für einen noch nicht gestarteten Ladevorgang zurückhalten.
- **WebSocket-Dienst:** Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt. Für externe Smart-Home-Anbindungen steht der MQTT-Hub mit den dokumentierten Topics zur Verfügung; das Webportal nutzt weiterhin HTTP-Abfragen. Die Luxtronik-Anbindung bleibt unverändert.

## Updatehinweise

- **Bare Metal:** Wie gewohnt über „System Update“ aktualisieren und anschließend die Seite neu laden. Meldet die Dienststeuerung eine tatsächliche Abweichung, nennt sie „System reparieren (Backup + Stable-Abgleich)“ als nächsten Schritt.
- **Docker:** Mit eingerichtetem Watchtower über „System Update“, sonst im bestehenden Compose-Ordner auf dem Host mit `sudo docker compose pull` und `sudo docker compose up -d` aktualisieren. Ein fester Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.5.5a` geändert.
- **Von 5.5.4 oder älter:** Das Update führt direkt auf 5.5.5a; die Updatehinweise von 5.5.5 gelten weiter.

## Rückfall

Rückfall auf 5.5.5: Docker in `.env` `E3DC_IMAGE_TAG=v5.5.5` setzen und `sudo docker compose up -d` ausführen; auf Bare Metal ist das beim Update angelegte verifizierte Backup der Rückweg. Einzelheiten stehen in der [Rückfall-Dokumentation](doc/Rollback.md), Abschnitt „Rückfall von 5.5.5a auf 5.5.5“. Die Einstellungen bleiben dabei unverändert, weil 5.5.5a keine neuen Einstellungen einführt. Unter 5.5.5 entfallen die oben genannten Korrekturen wieder.

---

# E3DC-Control v5.5.5

E3DC-Control 5.5.5 verbessert das Zusammenspiel von Speicher, Wallbox und Wärmepumpe und lernt die Lastprognose aus dem tatsächlichen Verlauf. Die eingestellte Verbraucherpriorität gilt auch beim Start. Fehlende oder langsam gemeldete Wallboxdaten bremsen den Speicher nicht mehr allein wegen der Datenlücke. Automatische Wärmepumpen-Zusatzfreigaben beachten „Min SoC“. Neu sind die Anzeige einer MQTT-Wärmepumpe, zwei getrennte Klima-Messpunkte und die openWB-Anmeldung über verschlüsselte Verbindungen. Die zentrale PV-Aufteilung und die Notstrom-Vorhaltung sind experimentell und standardmäßig aus.

## Änderungen

- **Speicher und Wallbox:**
  - Die optionale zentrale PV-Aufteilung berücksichtigt zuerst den Speicher-Kurvenbedarf. Einstellung: „Speicher & Konfiguration“ → „Experimentelle Speicherregelung“ → „Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“, standardmäßig „Aus (Standard)“.
  - Fällt eine Wallboxmessung aus, regelt der Speicher ohne diesen Ladepunkt weiter; Dashboard und Wallbox-Kachel warnen. Bei externen Wallboxen bleiben solche Zeiten als „Haus inkl. Wallbox (unbekannt)“ in der Bilanz und gehen nicht in das Lernen der Hausverbrauchsprognose ein.
- **Wallbox-Statusproben bis 30 Sekunden frisch:** Speicherregelung und Live-Anzeige akzeptieren gültige Wallbox-Statusproben bis zu einem Alter von 30 Sekunden.
  - Langsam antwortende openWB-Boxen lösen dadurch kein Umschalten der Entladesperre und keine falsche Meldung „Wallbox ohne Daten“ mehr allein wegen des Probenalters aus.
  - Die Frischegrenze für E3DC-Livedaten bleibt bei 15 Sekunden; ausdrücklich ungültige Messungen werden nicht gültig.
- **Wiederanlauf und kurze Messwertlücken:** Auch nach einem ausgeführten Direktstopp einer laufenden Ladung gilt der bestehende Wiederanlauf-Abstand. Kurz unplausible Messwerte können unter engen Bedingungen ein bestätigtes Angebot ohne neuen Schreibbefehl halten, höchstens zehn Sekunden innerhalb von 60 Sekunden. Schutzstopps bleiben unmittelbar wirksam.
- **Notstrom-Vorhaltung:**
  - Im selben Einstellungsbereich bietet „Notstrom-Vorhaltung“ die Auswahl „Aus (Standard)“, „Beobachten (keine Speicherbefehle)“ und „Halten“. Den Bedarf legen „Notstrom-Vorhalt am Abend (kWh Speicherinhalt)“, „Bezugszeit (Ortszeit)“ und „Versorgung mindestens bis (bestätigte Ortszeit)“ fest.
  - „Reserve-Netzladen (bei Halten)“ ist separat standardmäßig aus; dafür gilt „Höchster Bezugspreis (ct/kWh)“.
  - Die Funktion ist experimentell. Halten erhöht unter Umständen den Netzbezug; Nachladen verursacht Bezugskosten. E3DC-Control prüft weder die Notstromfähigkeit noch die Verluste der Anlage.
- **openWB und Fahrzeug:**
  - Eigene Konten und eine Zertifikatsbestätigung je Wallbox stehen unter „Wallbox & Fahrzeug“ → „Wallbox 1 – openWB Benutzerverwaltung“ beziehungsweise „Wallbox 2 – openWB Benutzerverwaltung“ zur Verfügung. Mit Konto wird der Status bevorzugt über verschlüsseltes MQTT gelesen.
  - Die Fahrzeuganzeige bevorzugt die laufende Stecksession. Cloud-Badges zeigen veraltete oder fehlgeschlagene Abfragen; Warnfarbe und Warnzeichen folgen dabei derselben Bedingung, auch bei zwischengespeicherten, veralteten Schätzwerten.
  - Bluelink pausiert Anmeldeversuche nach einer Kontoabmeldung.
- **Lastprognose:**
  - E3DC-Control trainiert die Haus- und Wärmepumpenprognose aus bis zu 30 Tagen gesicherter Minutenhistorie aller Wochentage und ergänzt den laufenden Tag. Unvollständige Tage, größere Messlücken und Abschnitte mit unbekanntem Wallboxanteil werden ausgeschlossen.
  - Gemessene Außentemperaturen fließen nur bei ausreichender Abdeckung ein. Fehlt für die Vorhersage die Wetterprognose, gilt das gemessene Trainingsmittel derselben Ortszeitstunde.
  - Die Plausibilitätsprüfung greift vor der Korrektur anhand früherer Prognoseabweichungen. Ein fehlgeschlagenes Nachtraining wird frühestens nach sechs Stunden wiederholt.
  - Unter „Standort & PV-Prognose“ stellt „Bisheriges ML-Training verwenden“ → „Ein“ das bisherige Verfahren wieder her; Standard ist „Aus“.
- **Wärmepumpe:**
  - Neue automatische PV-, Preis- und Tariffenster-Zusatzfreigaben beginnen erst ab „Min SoC (%)“ unter „PV-Überschuss-Boost“ → „Freigabe und Saison“. Bei aktivem Taktschutz behält ein laufender Verdichter seine belegte Mindestlaufzeit; vorübergehend sind dadurch Netzbezug oder Entladung unter Min SoC möglich. Schutzgrenzen bleiben vorrangig.
  - Neu ist die Auswahl „MQTT-Wärmepumpe (nur Anzeige)“ unter „Wärmepumpen Typ“; sie wird nicht automatisch aktiviert und steuert kein Gerät. Liegt nur die elektrische Summe aus Wärmepumpe und Zusatzheizung vor, wird ausschließlich `in/heatpump/power_w` gesendet; daraus entsteht kein COP.
  - Stiebel-ISG-Sollwerte werden nicht mehr als Isttemperaturen dargestellt; nicht belegte Messungen bleiben unbekannt.
- **Preissteuerung:**
  - Wirtschaftliches Netzladen berücksichtigt die tatsächlich benötigte Energiemenge und ausführbare spätere Ladefenster. Ohne eigene Bestandswerte beträgt die Mindestmenge 5 % der nutzbaren Speicherkapazität; die Werte stehen unter „Tarif & Strompreise“ → „Details zur Speicher-Netzladung“.
  - Spezialtarif und Octopus Heat erhalten ihre lokale Preisachse auch ohne Börsendaten. Ein verbindliches externes Luox-Steuerungsrecht sperrt automatisches Markt- und Reserve-Netzladen.
- **Klima, MQTT und Diagnose:**
  - Ein zweiter Klima-Messpunkt ergänzt Einzelwerte und Langzeitaufteilungen; Einrichtung über „Name Anlage 2“, „Zweiter Shelly-Zähler IP“, „Zählertyp Anlage 2“ und „Phase / Kanal“ im Klima-Bereich.
  - Unter „Schnittstellen & MQTT“ stehen „Werte zyklisch wiederholen (s)“ (Standard 0 = aus), „WP-Leistungs-Topic (optional)“ und „MQTT-Fahrzeug-Freigabeliste (optional)“.
  - Die standardmäßig ausgeschaltete „PV-Prognosediagnose“ unter „Standort & PV-Prognose“ ergänzt Quellen- und Messlücken je Fläche und Tracker, ohne die Regelung zu ändern.
- **Update und Betrieb:** Eine passende Web-Dienststeuerung wird nicht mehr allein durch einen alten Git-Stand blockiert. PiGuard-Bindung und Rechte zusätzlicher Webdateien werden beim Update berücksichtigt. Meldungen der Installationszentrale bleiben auch bei ungültigen Zeichen lesbar.

## Updatehinweise

- **Bare Metal:** Wie gewohnt über „System Update“ aktualisieren und anschließend die Seite neu laden. Meldet die Dienststeuerung eine tatsächliche Abweichung, nennt sie „System reparieren (Backup + Stable-Abgleich)“ als nächsten Schritt.
- **Docker:** Mit eingerichtetem Watchtower über „System Update“, sonst im bestehenden Compose-Ordner auf dem Host mit `sudo docker compose pull` und `sudo docker compose up -d` aktualisieren. Ein fester Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.5.5` geändert.
- **Neue Optionen:** Zentrale PV-Aufteilung, Notstrom-Vorhaltung und Reserve-Netzladen werden nicht automatisch eingeschaltet. Eigene gespeicherte Mindestmengen für Netzladung bleiben erhalten.
- **MQTT-Fahrzeugliste:** Eine leere Liste lässt den bisherigen generischen Eingang offen.
  - Nach Aktivierung gelten ausgeschlossene oder noch nicht eindeutig zugeordnete alte Werte nicht als bestätigter Fahrzeug-SoC. Bei aktiver Zielplanung rechnet E3DC-Control dann mit 0 %; bestehende Netzladefenster bleiben möglich.
  - Vor Aktivierung die exakten Fahrzeugnamen prüfen.
- **Messwerte und Statistik:** Bei Stiebel können zuvor ersatzweise angezeigte Werte entfallen. Alte Klima-Zeiträume werden nicht nachträglich auf einzelne Anlagen verteilt. Bei fehlenden externen Wallboxdaten bleibt deren Verbrauch im Hauswert enthalten; für bekannte planbare Lasten steht „Tarif & Strompreise“ → „Geplante Lastfenster“ zur Verfügung.
- **WebSocket-Dienst:** Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt. Für externe Smart-Home-Anbindungen steht der MQTT-Hub mit den dokumentierten Topics zur Verfügung; das Webportal nutzt weiterhin HTTP-Abfragen. Die Luxtronik-Anbindung bleibt unverändert.

## Rückfall

Die freigegebenen Rückfallziele bleiben unverändert. Vor einem Rückfall die [Rückfall-Dokumentation](doc/Rollback.md) lesen, Abschnitt „Rückfall von 5.5.5 auf 5.5.4“. Ein Rückfall auf 5.5.4 entfernt die in 5.5.5 neuen Einstellungen aus der aktiven Konfiguration; die vorher angelegte Sicherung enthält sie weiterhin. Ist an der openWB die Benutzerverwaltung oder HTTPS-Zwang aktiv, fällt die openWB-Anbindung unter 5.5.4 aus.

---

# E3DC-Control v5.5.4

5.5.4 bringt die Installationszentrale auf Bare Metal wieder in Betrieb: Module werden per Klick installiert und entfernt, die Dienste laufen mit dem Python-venv der Installation, und Karten, Dialoge und Konsolenmenüs sind gegen den tatsächlichen Stand geprüft. Die Speicherführung bei beobachteten Wallboxen und das Abendziel in `PV + Akku bis Untergrenze` sind neu geordnet, der Startknopf ändert den Lademodus nicht mehr, ein an der openWB gesetzter Stop gilt, und die openWB-Pro-Bereitschaft nach Ladeende hält nur noch mit Budget. Der PV-Boost der Wärmepumpe wird gehalten statt getaktet, das globale „Automatik darf steuern“ wirkt auch auf den Heizstab, die Lade- und Entladegrenzen folgen den Gerätegrenzen, unterhalb der Korridor-Untergrenze lädt der Speicher frei, und der Hausverbrauch der Tagesstatistik kommt aus der Energiebilanz. Neu und experimentell (Standard aus) ist eine Kostenhistorie je Viertelstunde. Dazu kommen Korrekturen für 32-Bit-Systeme, die Web-PIN-Sperrseite und eine „Jetzt“-Anzeige aus einer Quelle. Das Update benötigt keine zwingende Konfigurationsänderung.

## Installation und Installationszentrale

- Module werden auf Bare Metal wieder per Klick installiert und entfernt, über einen festen, root-eigenen Launcher mit Freigabeliste, Backup-Snapshot und zeitlich begrenztem Auftrag. Nach einem Raw-Import werden die Auto-Install-Regeln ausgewertet; „Blockiert“ erscheint nur mit Grund. Ohne Web-PIN gibt es einen Hinweis, keine Sperre. In Docker verweist die Oberfläche auf den Compose-Weg.
- Nach dem Speichern im Config-Editor richtet die Installationszentrale die betroffenen Dienste selbst ein: nur bestätigte, geänderte Module, Abhängigkeiten zuerst, Zustand und Grund je Schritt, Fortsetzen nach dem Neuladen und „Erneut versuchen“ nur für gescheiterte Schritte. Die Erstinstallation richtet die Rechte-Reparatur gleich mit ein. `pyserial` wird mit `pymodbus` installiert; ohne es startete der Heizstab-Dienst auf frischen Installationen nicht.
- Optionale Python-Dienste laufen mit dem Python-venv der Installation; ein Modul darf starten, sobald der Kerndienst installiert und aktiv ist.
- Karten zeigen den tatsächlichen Zustand: „Installiert, nicht aktiv“ statt „Installieren“, alle Blockergründe, Beschriftungen statt Schlüssel, kein „Installieren“ für Hochverfügbarkeit, Shadow und PV-Prognosediagnose; die HA-Rolle ist nur über Konsole 49 änderbar. Der MQTT-Hub und die Matter-Bridge melden ein Lebenszeichen, damit sie in Docker nicht fälschlich als „inaktiv“ erscheinen.
- Modul-Konfiguration ohne sichtbare Zugangsdaten, Wärmepumpentyp 6, Heizstab-Dialog mit Shelly-3EM-Feldern, PV-Prognosekarte mit Schalter „PV-Prognosediagnose“. Diagnosepaket und Backup-Status geben keine Pfade oder Geheimnisse preis.
- Konsole: Wärmepumpentyp und Adressen landen in der aktiven Konfiguration; Konsole 41 bietet alle Typen wie der Config-Editor und stoppt nur ausgeschlossene Dienste; Konsole 45 führt `npm ci` als Installationsbenutzer aus; Konsole 48 schreibt MQTT-Zugangsdaten nur noch in die aktive Konfiguration; die Vollentfernung läuft auch ohne Docker durch, entfernt den Rollenanker und fragt vor eingreifenden Optionen zurück; der Notfallmodus respektiert Hochverfügbarkeits-Standby und Shadow.
- Der WebSocket-Dienst ist Pflichtdienst; Karte und Dokumentation sagen, dass die Weboberfläche ihn derzeit nicht nutzt.

## Wallbox

- Beobachtete Wallboxen (openWB 2.x als Primary, `Aus`) wirken nur noch auf die Entladeseite des Speichers; die Ladekurve bleibt beim normalen Kurvenregler, `wbminsoc` hebt sie in `PV-Kurve ruhig` nicht an.
- openWB 2.x: Ladepriorität und eigener Lademodus werden gelesen, angezeigt und beratend bewertet, nie geschrieben. Ein an der openWB gesetzter Stop gilt als Nutzerpause bis zum Abstecken oder zur nächsten Wahl; ein dort gewähltes „Sofort“ bleibt stehen.
- `PV + Akku bis Untergrenze`: Reicht die PV nicht für Akku und Fahrzeug, endet die heutige Ladekurve bei `wbminsoc` statt beim normalen Abendziel, für alle Wallboxen.
- openWB Pro: Bestätigtes Abstecken beendet den Lückendeckel des Speichers. Ohne bekannte Korridorlage gibt es in `PV-Kurve ruhig` keine Akkustützung.
- Der Startknopf hebt Sperren auf und weckt das Fahrzeug, ändert aber den Lademodus nicht mehr; Schutzstopps bleiben; bei `Aus` sendet er keinen Befehl. Ein Wechsel in einen Modus mit Akkustützung hebt die Wiederanlaufsperre nach einem Kaskaden-Stop auf. Die Karte „Ladedauer (Stunden)“ der alten Wallbox-Ansicht ist entfernt.
- openWB Pro hält das Mindestangebot nach Fahrzeug-Ladeende nur noch mit ausreichendem Budget; ohne Budget folgt einmal 0 A, bei Rückkehr ein einzelner Strombefehl ohne Weckimpuls oder Phasenwechsel. Kurze Datenlücken halten ein stehendes Angebot höchstens 45 s, heben es aber nie an. Bei mehreren Wallboxen wird die fremde Verpflichtung genau einmal abgezogen. Der schnelle Start nach dem Abstecken bleibt.

## Speicher und Tarif

- Lade- und Entladegrenze folgen dem Gerätemaximum des Speichers; höhere oder unplausible Konfigurationswerte werden ersetzt und in der Konfigurationsprüfung gemeldet. Abgelehnte Leistungsvorgaben werden nicht mehr in jedem Zyklus wiederholt.
- Unterhalb der Korridor-Untergrenze setzt der Speicher keine Ladegrenze mehr unter den PV-Überschuss; E3DC lädt frei, mit Hysterese an der Untergrenze. Innerhalb des Korridors bleibt die Ladegrenze mit Abstand.
- Der Tarif-Halt gilt auch beim Netzboost der Wärmepumpe: Der Speicher deckt dann nur den Hausrest ohne Wärmepumpe.
- Feste Tarife mit kurzem günstigem Fenster: „günstig“ kommt aus den Tarifstufen; das Netzladen bleibt an das Fenster gebunden und lädt bis Ziel oder Fensterende. Die Vorschau im Config-Editor liest den Tagesplan.
- Der Planer rechnet ab dem aktuellen Zeitpunkt; vergangene Viertelstunden zählen nicht mehr als künftige Ladung. Vier Doppelzählungen im Speicherregler und im Diagramm sind behoben.

## Wärmepumpe und Heizstab

- Ist die Wärmepumpe nicht erreichbar, läuft der Energy Manager ohne Logik-Ausnahme weiter: ohne gültige Daten keine neue Freigabe, Mindestlaufzeiten bleiben.
- Der PV-Boost im Messwertbetrieb hält, solange die Voraussetzungen bestehen: keine fiktiven Lückenbuchungen, kein Takt, kein Ende bei erreichtem Ziel oder Saisonwechsel; nur der gemessene Netzanteil der Wärmepumpe zählt. Die Mindestlaufzeit bleibt als Hardwareschutz; `Aus` nimmt den Auftrag zurück, der Verdichter läuft seine Mindestlaufzeit zu Ende.
- Der Netzbezug-Stopp greift nur bei anhaltendem, der Wärmepumpe zugeordnetem Bezug (30 s über 2.500 W); ohne Einzelmessung zählt der gesamte Netzbezug abzüglich 200 W. Die Hausanschlussgrenze wirkt sofort.
- Tarif-Aufträge enden im Tarif-Halt nicht durch den SoC-Schutz innerhalb der Mindestlaufzeit; fehlende Luxtronik-Daten verlängern den Mindestlaufhalt um 60 s.
- SG-Ready: Die Heizgrenze sperrt die Freigabe nicht mehr; Warmwasser und Rücklauf werden unabhängig geprüft, ohne gültige Temperatur gibt es kein Signal.
- Die Quell-Erholung bremst einen PV-Boost nicht mehr bei deutlicher Einspeisung mit Prognosedeckung; geplante Fenster behalten sie.
- Saisonanzeige und Regelung zeigen dieselbe Saison; eine Rücknahme-Vormerkung aus einer einzelnen Lücke heilt, wenn die Anforderung zurückkehrt.
- Heizstab: Das globale „Automatik darf steuern“ wirkt auch auf Heizstab, ELWA, Shelly-Heizlüfter und das Wärmepumpen-Relais; ein beim Start eingeschaltet vorgefundenes eigenes Relais läuft seine Mindestlaufzeit zu Ende. Die ELWA wird je Zyklus über eine Verbindung angesprochen, die Zeitgrenze höchstens stündlich neu geschrieben, die Karte nennt Grund und nächsten Versuch statt eines Spinners. Zeigen Heizstab-Dienst und Energy Manager auf dasselbe Shelly-Relais, warnen Config-Editor und Installationszentrale; geschaltet wird wie bisher.

## Statistik, Kosten und Anzeige

- Der Hausverbrauch der Tagesstatistik stammt aus der Energiebilanz abzüglich jedes gemessenen Verbrauchers genau einmal. Tageswerte ab dem Update können deshalb von früheren abweichen; die letzten 30 Tage lassen sich mit einem Wartungsbefehl nachberechnen (Trockenlauf, Backup, Rückweg).
- Kostenhistorie je Viertelstunde (experimentell, Standard aus): festgeschriebene Preise, Akku-Mischpreis, Zeitraum Tag/Woche/Monat/Jahr mit Kalender, Zeile „Gesamt seit …“, CSV-Export; einmalige automatische Ergänzung der letzten 30 Tage nach dem Einschalten.
- Hybriddiagramm: Hinweisfeld abseits des Zeigers, Marktpreis der Direktvermarktung auch für vergangene Viertelstunden; saubere Preisflanken bei vergangenen Zeiträumen.
- 32-Bit-Systeme: Zeitachse der SoC-Prognose, Planbindung, Direktvermarktungs-Prüfungen und Kostenabrechnung sind korrigiert.
- Web-PIN: Die Sperrseite lädt nicht mehr ständig neu; nach der Anmeldung geht es auf die angeforderte Seite zurück, nur innerhalb der Anwendung; Matter- und Systemmetrik-Seiten zeigen die Sperrseite statt einer abgebrochenen Seite.
- „Jetzt“ auf Karte, Diagramm, Mobil und Kopfzeile kommt aus einer Quelle und nennt Korridorlage und tatsächliche Regelart; „E3DC regelt frei“ erscheint nur bei tatsächlich freier Regelung.
- Regelruhe-Diagnose per POST mit CSRF-Schutz, Docker-Vorauswahl „neuester Lauf“, ZIP bis 30 MB; Oberflächentexte ohne Du-Form.

## Updatehinweise

- **Bare Metal:** Das Update wie gewohnt über **System Update** in der Weboberfläche starten; danach die Seite neu laden. Der Modul-Launcher der Installationszentrale wird dabei eingerichtet.
- **Docker:** Mit eingerichtetem Watchtower über **System Update**, sonst auf dem Host im bestehenden Compose-Ordner mit `sudo docker compose pull` und `sudo docker compose up -d` aktualisieren. Einen festen Pin in `.env` bewusst auf `E3DC_IMAGE_TAG=v5.5.4` ändern. Die Modul-Installation per Klick gibt es in Docker nicht; die Oberfläche verweist auf den Compose-Weg.
- **Konfiguration:** Keine zwingende Änderung. Die Kostenhistorie bleibt standardmäßig aus (Schalter „Kostenansicht je Viertelstunde“ im Config-Editor unter Tarif & Strompreise). Liegt die konfigurierte Lade- oder Entladeleistung über dem Gerätemaximum des Speichers oder unter 300 W, gilt der Gerätewert; die Konfigurationsprüfung weist darauf hin.
- **Heizstab:** Steht „Automatik darf steuern“ auf Aus, sendet der Heizstab-Dienst ab diesem Update keine Schaltbefehle mehr an Heizstab, ELWA, Shelly-Heizlüfter oder das Wärmepumpen-Relais; bisher schaltete er trotz globalem Aus. Wer den Heizstab weiter automatisch betreiben möchte, lässt die Automatik eingeschaltet oder prüft die lokale Einstellung „PV-Auto“ des Heizstabs.
- **Statistik:** Der Hausverbrauch der Tagesstatistik wird ab dem Update nach der Energiebilanz berechnet. Vergangene Tage bleiben unverändert, bis der Wartungsbefehl aus `doc/Statistik_Wartung.md` ausgeführt wird (Standard ist ein Trockenlauf).
- **Wallbox:** Der Startknopf ändert den Lademodus nicht mehr. Wer bisher den Startknopf zum Moduswechsel genutzt hat, wählt den Modus auf der Wallbox-Seite. Die Karte „Ladedauer (Stunden)“ der alten Ansicht entfällt. Die openWB-Pro-Bereitschaft nach Fahrzeug-Ladeende hält nur noch mit Budget.
- **Wärmepumpe:** `Aus` nimmt den Auftrag sofort zurück, ein laufender Verdichter behält seine Mindestlaufzeit (Hardwareschutz).
- **Konsole:** Konsole 48 schreibt MQTT-Zugangsdaten nur noch in die aktive Konfiguration; bestehende Einträge in der Altdatei bleiben erhalten. Der WebSocket-Dienst bleibt installiert und ist Pflichtdienst, auch wenn die Weboberfläche ihn derzeit nicht nutzt.
- **Von 5.5.3c oder älter:** Das Update führt direkt auf 5.5.4. Dafür gelten die Updatehinweise von 5.5.3c, 5.5.3b, 5.5.3a und 5.5.3 weiter unten.

## Bekannte Grenzen

- Die Kostenhistorie ist experimentell: Der Erlös bei Direktvermarktung ist eine gekennzeichnete Näherung, alte Minutenhistorien enthalten keine historischen Marktpreise, und der Ressourcenbedarf auf kleinen Systemen (Raspberry Pi mit SD-Karte) ist noch nicht im Feld gemessen. Rückmeldungen dazu sind willkommen.
- Die Modul-Installation per Klick ist auf Bare Metal eingerichtet; Docker verwendet weiter den Compose-Weg.
- Hinter einem TLS-Proxy mit Pfadpräfix fällt der Rücksprung nach der PIN-Anmeldung auf das Dashboard zurück.
- Ein an der openWB gesetzter Stop wird nur als Nutzerpause erkannt, wenn der Statuswechsel innerhalb von 10 s beobachtet wird; bei längeren Abfragezyklen erscheint „Herkunft unbekannt“.
- Die Gerätegrenzen des Speichers aus den Systemdaten sind erst auf wenigen Anlagen und Firmwareständen bestätigt; ohne gültige Systemdaten gilt die Konfiguration wie bisher.
- Bei gleicher Shelly-Adresse und gleichem Relais für Heizstab-Dienst und Energy Manager gibt es nur eine Warnung; eine Besitzregel folgt in einer späteren Version.
- Innerhalb des Korridors bleibt die bisherige Ladegrenze mit Abstand; nur unterhalb der Untergrenze lädt der Speicher frei.
- Der WebSocket-Dienst wird von der Weboberfläche derzeit nicht genutzt; ob er entfällt oder wieder genutzt wird, ist offen.

## Rückfall

Die freigegebenen Rückfallziele bleiben unverändert. Für Docker gilt der in der Update-Policy ausgewiesene Docker-Rollback-Root; auf Bare Metal bleibt ein verifiziertes Datei-Backup der sichere Rückweg. Vor einem Rückfall die [Rückfall-Dokumentation](doc/Rollback.md) lesen. Ein Rückfall auf 5.5.3c oder älter stellt den bisherigen Hausverbrauch der Tagesstatistik nicht automatisch wieder her; die Wartungsbefehle haben einen eigenen Rückweg.

---

# E3DC-Control v5.5.3c

E3DC-Control 5.5.3c ist ein Korrekturupdate für die Einrichtung des Energy
Managers (Wärmepumpe, SG-Ready, Heizstab) bei einer Neuinstallation auf Bare
Metal. Wallbox-, Speicher-, Wärmepumpen- und Hardwarelogik entsprechen
unverändert 5.5.3b.

## Korrekturen

- **Energy Manager ließ sich nicht einrichten:** Beim Einrichten des Energy
  Managers brach der Installer mit „Pflichtpfad ist nicht eindeutig
  systemd-tauglich: …/bin/python3“ ab. Der Python-Interpreter einer normalen
  Programmumgebung (venv) ist eine Verknüpfung; deren Ziel wird an anderer
  Stelle bereits geprüft. Die Einrichtung akzeptiert ihn jetzt. Die
  Programmdateien der Dienste dürfen weiterhin keine Verknüpfung sein.
  Bereits laufende Energy-Manager-Installationen waren nicht betroffen.

## Updatehinweise

- **Bestehende Installationen:** Wie gewohnt über **System Update** bzw. das
  Docker-Update; eine Konfigurationsänderung ist nicht nötig. Ein fester Pin in
  `.env` wird bewusst auf `v5.5.3c` geändert.
- **Neuinstallation, bei der der Energy Manager abbrach:** Die übrige
  Installation ist vollständig. Im Webportal über **System Update** auf 5.5.3c
  aktualisieren, danach im Installationsordner `bash ./e3dc-setup` starten und
  im Expertenmenü den Energy Manager erneut einrichten.
- **Von 5.5.3a oder älter:** Das Update führt direkt auf 5.5.3c. Dafür gelten
  die Updatehinweise von 5.5.3b und älter weiter unten.

---

# E3DC-Control v5.5.3b

E3DC-Control 5.5.3b ist ein Korrekturupdate für die Neuinstallation auf
Bare Metal. Wallbox-, Speicher-, Wärmepumpen- und Hardwarelogik entsprechen
unverändert 5.5.3a.

## Korrekturen

- **Neuinstallation brach bei den Systemrechten ab:** Seit 5.4.5 verlangte die
  Einrichtung von Web-Wrapper und sudoers einen bereits installierten
  Stable-Updater, den es bei einer Neuinstallation noch nicht gibt. Die
  Installation endete in Schritt 1 mit „Der root-eigene Stable-Updater ist
  nicht sicher nutzbar“. Bei einer Neuinstallation werden Wrapper und sudoers
  jetzt einmalig aus dem geklonten Stand eingerichtet, solange noch keine
  dieser Dateien existiert. Bestehende Installationen behalten die Prüfung
  über den Stable-Updater.
- **Raspberry Pi OS Trixie (Debian 13):** Trixie legt neue Dateien
  gruppenbeschreibbar an. Die Schutzprüfungen lehnten den geklonten Ordner
  deshalb ab („Apache-Schutz für Daten-, Log-, Ramdisk- und Temp-Pfade konnte
  nicht aktiviert werden“). Der Installer entzieht den Programmdateien und dem
  Python-venv jetzt das Gruppen- und Fremdschreibrecht und legt Dateien des
  Installationsbenutzers mit sicheren Rechten an.
- **Watchdog auf Bookworm:** systemd 252 (Debian 12) meldet einen noch nicht
  eingerichteten Dienst anders als neuere Versionen; die Watchdog-Einrichtung
  brach daran ab. Das ist behoben.
- **systemd 257 (Debian 13):** Für noch nicht eingerichtete Dienste meldet
  systemd 257 weniger Angaben. Die Dienstprüfung und die Watchdog-Einrichtung
  werten das jetzt richtig aus, ohne die übrigen Prüfungen abzuschwächen.
- **Webportal bei der Neuinstallation:** Die Schutzprobe für Laufzeitordner
  akzeptiert für einen noch nicht angelegten Ordner eine fehlende Seite (HTTP
  404). Sobald ein Ordner existiert, gilt weiterhin ausschließlich „Zugriff
  verweigert“ (HTTP 403).
- **Erneuter Versuch nach einem Abbruch:** Ein abgebrochener
  Installationsversuch lässt sich mit derselben Anleitung erneut starten und
  wird fortgesetzt.

## Updatehinweise

- **Bestehende Installationen:** Wie gewohnt über **System Update** bzw. das
  Docker-Update; eine Konfigurationsänderung ist nicht nötig. Ein fester Pin in
  `.env` wird bewusst auf `v5.5.3b` geändert.
- **Abgebrochene Neuinstallation:** Im Installationsordner `git pull` ausführen
  und die Installation mit `bash ./e3dc-setup` erneut starten.
- **Von 5.5.3 oder älter:** Das Update führt direkt auf 5.5.3b. Dafür gelten
  die Updatehinweise von 5.5.3a und 5.5.3 weiter unten.
- **Rückfall:** Ein Rückfall auf 5.5.3a oder älter hebt diese Korrekturen
  wieder auf; laufende Installationen sind davon nicht betroffen.

---

# E3DC-Control v5.5.3a

E3DC-Control 5.5.3a ist ein Korrekturupdate für Docker-Installationen mit
Wärmepumpen-Steuerung. Wallbox-, Speicher-, Wärmepumpen- und Hardwarelogik
entsprechen unverändert 5.5.3.

## Korrektur

- **Neustart desselben Containers:** Nach einem Neustart des Rechners, nach
  `docker compose restart` oder nach `docker compose up -d` auf einen
  bestehenden Container blieben die Regeldienste gestoppt. Im Log stand
  „Private Laufzeitdaten konnten nicht sicher migriert werden“. Ursache: Die
  Startprüfung kannte die Zustandsdateien der Wärmepumpen-Steuerung im privaten
  Steuerordner nicht. Sie lässt jetzt genau diese drei Dateien samt ihrer
  temporären Dateien zu, mit bis zu 1 MiB je Datei. Die Zustände bleiben beim
  Neustart erhalten.
- **Verständliche Meldung:** Andere unbekannte Einträge sperren weiterhin den
  Start der Regeldienste. Die Meldung nennt jetzt die Art des Speichers und den
  Dateinamen, zum Beispiel
  `private_store_unknown_entry kind=control name=…`.

## Updatehinweise

- **Docker:** Wie gewohnt über den Knopf **System Update** (mit eingerichtetem
  Watchtower) oder auf dem Host mit `sudo docker compose pull` und
  `sudo docker compose up -d`. Läuft der Container bereits in der oben
  beschriebenen Schleife, ist die Weboberfläche nicht erreichbar; dann die
  beiden Befehle auf dem Host ausführen. Ein fester Pin in `.env` wird bewusst
  auf `v5.5.3a` geändert.
- **Bare Metal:** Nicht betroffen. Das Update kann wie gewohnt über
  **System Update** eingespielt werden; eine Konfigurationsänderung ist nicht
  nötig.
- **Von 5.5.2 oder älter:** Das Update führt direkt auf 5.5.3a. Dafür gelten
  die Updatehinweise von 5.5.3 weiter unten.
- **Rückfall:** Ein Rückfall auf 5.5.3 oder älter hebt diese Korrektur wieder
  auf.

---

# E3DC-Control v5.5.3

5.5.3 korrigiert die Zeitbasis der E3/DC-Historie und die Tagesbilanz, behebt eine dauerhaft gesperrte Wärmepumpen-Startfreigabe bei Stiebel ISG mit SG-Ready und gibt der Lastspitzenkappung Vorrang vor dem Tarif-Halt. Neu sind das experimentelle Tariffenster-Heizen (Standard Aus), ein messwertgeführter PV-Boost ohne Startreservierung, eine Wärmepumpen-Vorschau mit Pumpensignalen und Hover-Texte für alle Felder des Config-Editors. Das Update benötigt keine zwingende Konfigurationsänderung.

## Wallbox

- In `PV-Kurve ruhig` gilt unter dem Kurvenkorridor ein Wolken-Kontingent. Am Kontingentende folgt im selben Zyklus einmalig Weiterladen aus PV, ein getragener 1p-Abstieg oder Stop; der Speicher stützt bis zur Bestätigung höchstens 30 s.
- Nach einem Kaskadenabstieg von 3p auf 1p startet die openWB Pro mit dem konfigurierten Mindeststrom statt fest mit 6 A.
- Stammt der externe Hausverbrauchsanteil aus einem Altwert, startet keine externe Wallbox und erhöht weder Strom noch Phasenzahl; Absenkungen und Schutzabschaltungen wirken sofort.

## Speicher

- Batterie-Vitals nutzt bei fehlendem Modul-SoH den BMS-Wert `BAT_ASOC` als gekennzeichnete Näherung je Schrank.
- Verbraucherleistungen zählen in Budget und Bilanz genau einmal, auch in gemischten Installationen mit E3/DC- und externen Wallboxen.
- Eine aktive Lastspitzenkappung hat Vorrang vor dem Tarif-Halt: Sie kappt Viertelstundenspitzen mit dem Akku auch während eines Boosts und sperrt den Tarifstart nicht.

## Wärmepumpe

- Tariffenster-Heizen (experimentell, Standard Aus) verschiebt bei Octopus Heat belegte Wärmebedarfe in günstige Zeitfenster; Schattenbetrieb ohne Steuerbefehl ist möglich.
- `heat_price_boost_scope` gilt für Tarif- und Negativpreis-Boost, `heat_grid_boost_max_outdoor_c` begrenzt Heizungs-Boosts nach Außentemperatur.
- Im Luxtronik-Messwertbetrieb reserviert der PV-Boost keine feste Leistung; ein gehaltener Boost darf bei Kurvenbedarf weiterlaufen, wenn die Restprognose Akkuziel und Wärme deckt.
- Die Warmwasser-Grundstellung folgt dem Timer auch während E3DC-Datenlücken; Ferien- oder Frostschutzmodus der Wärmepumpe sperrt neue Boosts.
- **Stiebel ISG mit SG-Ready-Schreiben:** Die Startfreigabe lief bisher ab, bevor geschrieben wurde, und blieb danach gesperrt. Jetzt gelten mindestens 150 s Startfenster, und nach einer abgelaufenen Freigabe wird wieder entsperrt.
- `grid_start_limit` unter 1500 W Betrag wird nie erreicht; die Konfigurationsprüfung warnt jetzt davor.

## Prognose und Statistik

- Die E3/DC-Historie lag bisher um eine bzw. zwei Stunden zu spät. Sie wird jetzt in lokaler Gerätezeit angefragt; ältere Tage liest die Prognosediagnose automatisch nach.
- Die Tagesbilanz für Haus, Netz und Akku umfasst jetzt den Kalendertag (bisher in der Sommerzeit 22 bis 22 Uhr). Tageswerte ab dem Update können deshalb von früheren abweichen.

## Webportal und Diagnose

- Wärmepumpen-Vorschau mit Pumpensignalen (HUP, BUP, BOSUP, ZIP, EVU) und Durchfluss; `wp_heating_circuit_pump` wählt das Heizkreispumpensignal.
- Hover-Texte für alle Felder im Config-Editor.
- `heat_tariff_diagnostics.php` liefert einen lesenden Tagesexport für das Tariffenster-Heizen.

## Updatehinweise

- **Bare Metal:** Das Update wie gewohnt über **System Update** in der Weboberfläche starten. Nach erfolgreichem Update die Seite neu laden.
- **Docker:** Mit eingerichtetem Watchtower über **System Update**, sonst auf dem Host im bestehenden Compose-Ordner mit `sudo docker compose pull` und `sudo docker compose up -d` aktualisieren. Einen festen Pin in `.env` bewusst auf `E3DC_IMAGE_TAG=v5.5.3` ändern. Einen laufenden Watchtower vor einem manuellen Helferaufruf pausieren (`sudo docker compose --profile auto-update stop watchtower`) und danach wieder starten.
- **Konfiguration:** Tariffenster-Heizen bleibt standardmäßig aus (`heat_tariff_shift_mode = off`). Neue Schlüssel werden mit sicheren Standards vorbelegt.
- **Auswertungen:** In `waermepumpe.json` und den Luxtronik-Archivzeilen enthalten `ZUP` und `Ventil.-BOSUP` ab dieser Version den Ein/Aus-Wert; der Prozentwert steht unter `ZUP %` bzw. `Ventil.-BOSUP %`.
- **Von 5.4.x:** Zusätzlich gelten die Hinweise von 5.5.0 und 5.5.2 weiter unten. Details stehen in [doc/Update.md](doc/Update.md).

## Rückfall

Die freigegebenen Rückfallziele bleiben unverändert. Für Docker gilt der in der Update-Policy ausgewiesene Docker-Rollback-Root; auf Bare Metal bleibt ein verifiziertes Datei-Backup der sichere Rückweg. Vor einem Rückfall die [Rückfall-Dokumentation](doc/Rollback.md) lesen.

---

# E3DC-Control v5.5.2

5.5.2 beruhigt die Wallbox-Regelung, führt die Fahrzeug-SoC-Hochrechnung innerhalb derselben Stecksession fort und ergänzt den monatlichen Batterie-Vitalverlauf. Wärmepumpenaufträge überbrücken kurze Datenlücken; PV-Sollwerte und Warmwasser-Timer werden zuverlässiger gehalten. Die neue Wärmepumpenansicht und der Stiebel-ISG-SG-Ready-Ausgang sind experimentell und standardmäßig aus. Das Update benötigt keine Konfigurationsänderung.

## Wallbox

- Ein gemeinsamer Strombeschluss je Regelzyklus und Ladepunkt gilt jetzt auch für schnelle Netzbegrenzung, Keepalive und Startwiederholung. Ein fälliger Grid-Wächter reserviert seine Obergrenze vor der normalen Regelung; er senkt ausschließlich gemessen ladende Wallboxen mit einem Angebot über 6 A auf 6 A, erhöht keinen Strom und startet keine Ladung.
- openWB Pro: Wiederanlauf nach einem Phasenwechsel und Start-Weckimpuls greifen wieder über den gemeinsamen Befehlsweg. Der neue Schlüssel `wb<n>_openwb_pro_unplug_offer` bestimmt je Ladepunkt das einmalige Angebot nach erkanntem Abstecken: `safe` (Standard, auch bei ungültigem Wert) setzt 0 A; `fast_start` setzt 6 A für einen schnelleren Start beim nächsten Anstecken. Danach übernimmt die normale Regelung; Nutzer-`Aus` bleibt maßgeblich.
- Die Defizitkaskade führt einen erforderlichen Phasenabstieg auch im Startfenster vollständig aus. Ob der Speicher das Startfenster stützen kann, ergibt sich aus seiner wirksamen Entladereichweite, Hausverbrauch und PV-Leistung; unbekannte Speicherdaten geben keine Stützung frei.
- `wb_grid_import_settle_s` (Standard 10 s, 0 = aus, höchstens 30 s) gibt dem Speicher nach neuem Netzbezug und einer Stromanhebung Zeit zum Ausgleichen. Das gilt nur innerhalb seiner belegten Reichweite; Hausanschlussgrenzen, Nutzer-`Aus`, Notstromreserve und fehlende Stützungsfreigabe wirken sofort.
- Bei einzelnen ungültigen Liveproben bleibt der zuletzt ausgeführte Strom höchstens 10 s nach der letzten gültigen Probe stehen, je Ladepunkt insgesamt höchstens 10 s in 60 s und nur mit geeignetem vorherigem Messbeleg. Es gibt dabei keine Anhebung; harte Schutzgrenzen wirken sofort.
- In `PV + Akku bis Untergrenze` und `Sofort bis Preislimit` ohne Preis-/Netzfenster verwendet die Haltezone an `wbminsoc` den veröffentlichten PV-Rahmen des Speicherreglers. Unter der Untergrenze entsteht daraus keine neue Akkustützung. Die Abrundung auf zulässige Stromstufen berücksichtigt kleine numerische Abweichungen.
- Die Steckeranzeige leitet eine Verriegelung nur noch aus einem tatsächlich gemeldeten Verriegelungsbit ab; ein gestecktes Kabel allein zeigt kein geschlossenes Schloss.

## Fahrzeug-SoC

- Die Hochrechnung läuft innerhalb derselben bestätigten Stecksession auch mit älterem Cloudanker weiter. Bis 20 Prozentpunkte über dem bestätigten Fahrzeugwert darf sie regeln; darüber bleibt sie als „geschätzt, unbestätigt“ reine Anzeige. Eine fehlende Bestätigung durch den Wallbox-Dienst nach fünf Minuten sperrt die Regelwirkung ebenfalls.
- Neuere Cloudwerte werden am Messzeitpunkt verankert und gegen die seitdem geladene Energie geprüft. Widersprüchliche Korrekturen sperren die Schätzung der Stecksession. Eine nicht ausreichend eingrenzbare Lücke im Zählerverlauf bleibt reine Anzeige (`soc_anchor_history_incomplete`), statt ein Ladeziel freizugeben.

## Speicher

- Die Stützungsfreigabe der Wallbox (`battery_support_authorized`, `battery_support_reason`) steht bei einer ausdrücklichen Entscheidung im selben Zyklus im veröffentlichten Wallbox-Rahmen. Haus- und Wallboxverbrauch werden anhand zeitlich zusammengehöriger Messungen abgeglichen, damit einzelne verzögerte Messwerte kein doppeltes Budget erzeugen.
- Die PV-only-Entladebegrenzung erhält eine Zustandsverriegelung mit 500-W-Einschaltgrenze und einem bestätigten Leerlauf aller gesteckten Ladepunkte unter 300 W über 45 s zum Lösen. Ein Totband von 200 W beruhigt die Nachführung; harte Begrenzungen wirken sofort, ungültige Messwerte belegen keinen Leerlauf.
- Eine Wärmepumpen-PV-Freigabe lässt den bestehenden Speicherausgang unverändert. Sie erzeugt keinen eigenen `IDLE`-/`DISCH`-Befehl und keine zusätzliche Entladegrenze.
- Die Vitals-Seite zeigt einen monatlichen Batterie-Vitalverlauf mit SoH, Zyklen, Kapazität, Temperaturen und Zellspannungsspreizung. Bei vollständiger Tageshistorie kommt die Lade-/Entladeenergie des Vormonats hinzu. Die Aufzeichnung unter `data/battery_vitals_history.json` ist rein diagnostisch, auf 240 Monatsstände begrenzt und hat keine Regelwirkung; fehlende Werte bleiben `null` mit Qualitätsgrund.

## Wärmepumpe

- Im Messwertbetrieb beendet ein Verdichter, der wegen der Anlagenhysterese noch nicht startet, den PV-Boost nicht mehr über die allgemeine Nachfrageprüfung. Ein gesetzter Sollwert gilt weiterhin nicht als Nachweis eines Verdichterlaufs.
- Der Luxtronik-Warmwasser-Komforttimer stellt die Grundstellung ohne positive Boost-Haltezeit ein. Am SG-Ready-Ausgang läuft eine Timer-Nachfrage weiterhin über den zentralen Startweg mit Budget, Signalhalt und Wiedereinschaltsperre.
- Kurze E3DC-Datenlücken brechen laufende Aufträge nicht sofort ab: automatische PV-, Preis- und Pre-Dump-Aufträge werden bis zu 45 s, Nutzeraufträge und der Warmwasser-Timer bis zu 300 s überbrückt. Währenddessen startet kein neuer Auftrag und kein Sollwert steigt. Unbekannte Lückendauer und unabhängige Schutzgründe erlauben keine verlängerte Freigabe.
- Die Wiedereinschaltsperre `wp_restart_block_min` (Standard 20 min) zählt ab gemessenem Verdichterstillstand; die zusätzliche Sperre nach einer Rücknahme bleibt bestehen, maßgeblich ist das spätere Ende. Ohne messbaren Stillstand verwendet die Regelung die vorhandenen Rücknahme- und Stillstandsbelege konservativ.
- `manual_boost_min_soc` (Standard 25 %) ist die Startschwelle für den manuellen Boost. Ein späteres Unterschreiten beendet ihn regulär nach Mindestlaufzeit und Signalhalt, nicht sofort; die unabhängige Sicherheitsabschaltung unter `min_soc` minus 5 Prozentpunkten bleibt wirksam. iDM, Dimplex und SG Ready folgen denselben Regeln für Datenlücken und manuellen Boost.
- Stiebel ISG kann mit `stiebel_isg_sg_ready_write = 1` experimentell SG-Ready-Eingang 1 schreiben (Standard `0`, aus). Der Ausgang folgt der zentralen Entscheidung, schreibt bei Zustandswechseln und liest zurück. Ein konfigurierter Shelly-SG-/EVU-Kontakt hat Vorrang. Voraussetzungen, Grenzen bei Verbindungsverlust und Testanleitung stehen in der [Stiebel-Dokumentation](doc/Stiebel_Eltron_ISG.md).
- Shelly-SG-Relais an Stiebel werden anhand ihres tatsächlichen Relaiszustands bewertet; eigener Heizbetrieb der Wärmepumpe gilt nicht als fremder SG-Befehl. Wiederholtes fremdes Einschalten wird diagnostiziert und nicht fortlaufend überschrieben.
- „Warmwasser sofort“ benötigt an SG-Kontakten und iDM keinen PV-Überschuss und keine positive Budgethöhe, aber weiterhin ein frisches Speicher-Budget und die bestehenden Start- und Schutzfreigaben. Nutzer-`Aus` räumt zugehörige Anforderungsmerker auf; unterbrochene Befehle zeigen ihren Haltegrund.
- Warmwasser-Befehle außerhalb von „Warmwasser sofort“ brechen bei Nicht-Luxtronik-Wärmepumpen (iDM, Dimplex, Shelly-SG) den Regelzyklus nicht mehr wegen einer unbelegten internen Variable ab.

## Webportal

- Neue experimentelle Wärmepumpenansicht mit Anlagenbild aus Messwerten, Mobilansicht und gemerkter Ansicht. `wp_page_preview_enable = 1` schaltet sie frei (Standard `0`, aus); die Bedienaktionen bleiben dieselben. `wp_buffer_sensor` (Standard `none`) wählt optional einen Pufferfühler ausschließlich für die Anzeige. Die [Ansichten-Dokumentation](doc/Frontend_Ansichten.md) enthält eine kurze Testanleitung.
- Der Zwischenspeicher der Hausanzeige ist für die HA-Synchronisierung lesbar.

## Diagnose

- Der Live-Dienst schreibt den E3DC-Anmeldenamen nicht mehr ins Log; Host und Port bleiben sichtbar. Auch die Duplikatbereinigung und die Migration alter Luxtronik-Konfigurationen maskieren Anmeldenamen. Die RSCP-Diagnose blendet Authentifizierungsdaten und den Schlüssel aus.
- `luxtronik.json` enthält den Haltegrund je Wärmepumpenkanal, Haltegrund und Haltentscheidung des PV-Boosts (`heatpump_pv_hold_reason`, `heatpump_pv_hold_decision`) sowie die zuletzt angenommene Rücknahme des Boost-Signals (`heatpump_pv_last_signal_release`).
- Das Speicherprotokoll zählt jeden gesendeten `POWER_SETTINGS`-SET und fasst wiederholte Ausgaben zusammen. Eine Sammelzeile erscheint spätestens nach 60 s; Wechsel in oder aus „Entladen 0 W“ bleiben einzeln sichtbar, andere Grenzklassenwechsel erhalten höchstens alle 10 s eine eigene Zeile.

## Update

- Die Gesundheitsprüfung des Containers wertet einen normalen Zustandswechsel laufender Prozesse nicht mehr als Fehler. Auf langsamen Systemen brach das Update über den Host-Helfer dadurch bisher gelegentlich ab.
- Die Rechte-Reparatur überspringt zwischenzeitlich verschwundene oder ersetzte Laufzeitdateien, statt deswegen die gesamte Reparatur abzubrechen.
- Aufbewahrte Belege früherer abgebrochener Updates werden verständlich gemeldet.
- Installierte Dienste aus dem Dienstkatalog werden beim Update an das aktive venv gebunden. Ein Hinweis zum manuellen Löschen eines alten venv erscheint erst, wenn keine Dienstdefinition mehr darauf verweist.

## Updatehinweise

- **Bare Metal:** Das Update wie gewohnt über **System Update** in der Weboberfläche starten. Der Installer installiert den veröffentlichten Stable-Stand. Nach erfolgreichem Update die Seite neu laden.
- **Docker:** Mit eingerichtetem Watchtower über **System Update**, sonst auf dem Host im bestehenden Compose-Ordner mit `sudo docker compose pull` und `sudo docker compose up -d` aktualisieren. Einen festen Pin in `.env` bewusst auf `E3DC_IMAGE_TAG=v5.5.2` ändern. Bei älteren Installationen vorher den tatsächlich verwendeten Host-Updater nach der [Docker-Dokumentation](doc/Docker_Dokumentation.md) aktualisieren; das Containerimage ersetzt diese Hostdatei nicht. Container bei beendeter Fahrzeugladung und ohne laufenden Phasenwechsel neu erstellen.
- **Konfiguration:** Die neuen experimentellen Funktionen bleiben ohne Opt-in aus. Für die Wärmepumpenansicht und das Stiebel-Schreiben gelten die verlinkten Testanleitungen; die Betriebsdokumentation nennt Voraussetzungen und Rücknahme.
- **Von 5.4.x:** Zusätzlich gelten die Update- und Konfigurationshinweise sowie die bekannten Einschränkungen von 5.5.0 weiter unten. Details zum aktuellen Updateweg stehen in [doc/Update.md](doc/Update.md).

## Rückfall

Die freigegebenen Rückfallziele bleiben unverändert. Für Docker gilt der in der Update-Policy ausgewiesene Docker-Rollback-Root; auf Bare Metal bleibt ein verifiziertes Datei-Backup der sichere Rückweg. Vor einem Rückfall die [Rückfall-Dokumentation](doc/Rollback.md) lesen. Die Korrekturen und neuen Funktionen von 5.5.2 stehen auf älteren Programmständen nicht zur Verfügung.

---

# E3DC-Control v5.5.1

E3DC-Control 5.5.1 verbessert an der openWB Pro und am E3DC-Direktvertrag die Phasenreservierung und den bestätigten Wiederanlauf der Hochschaltung 1p→3p, ergänzt ein optionales 10-Minuten-Fenster für einen früheren 3p-Start, härtet den Wärmepumpen-Kanalbesitz (geordnete Rücknahme, alleiniger SHI-Schreiber) und ergänzt einen experimentellen Netzboost bei Negativpreisen. Das Diagnosepaket der Installationszentrale pseudonymisiert jetzt Geräte- und Netzwerkkennungen, und die API akzeptiert zusätzlich den Header `Authorization: Bearer`. Alle neuen Schalter sind standardmäßig ausgeschaltet; eine Konfigurationsänderung ist für das Update nicht nötig.

## Wallbox

- **Hochschaltung 1p→3p, Reservierung:** An der openWB Pro und am E3DC-Direktvertrag reserviert der Speicherregler vor jedem Geräteausgang jetzt die bisher laufende Leistung beziehungsweise den Wiederanlauf mit 6 A je Phase (rund 4,14 kW), nicht mehr den bisherigen einphasigen Strom auf drei Phasen umgerechnet (bisher bis zu rund 20 kW). Bei mehreren Wallboxen bleibt die Stromzuteilung zum Schutz des Hausanschlusses weiterhin dreiphasig; die dadurch mögliche Begrenzung auf etwa ein Drittel der Leistung bleibt eine bekannte Einschränkung.
- **Wartegrenze und Rückzug:** Ein Auftrag endet ohne Geräteausgang, wenn 90 s lang keine ausreichende Freigabe kommt, eine erteilte Freigabe 90 s ungenutzt bleibt oder die Regelung die Hochschaltung zwei Zyklen lang nicht mehr anfordert. Danach folgt der nächste Versuch frühestens nach `wb_phase_retry_block_s` (Standard 900 s); Vorlauf, Export-Wh-Konto und das 10-min-Fenster werden erst danach neu verdient.
- **Bestätigter Wiederanlauf:** Nach dem Phasenwechsel begrenzt die Regelung jeden Strom auf die freigegebene Reservierung, bis der Wiederanlauf unter Last bestätigt ist (mindestens drei Messungen über 500 W, stabil über 10 s). Bis zum Ende der Reservierung bleibt die Umrechnung dreiphasig; ein zwei- beziehungsweise einphasig ladendes Fahrzeug erreicht in dieser Zeit deshalb höchstens etwa zwei Drittel beziehungsweise ein Drittel des Budgets. Diese bekannte Grenze bleibt unverändert.
- **Experimentelles 10-min-Fenster 1p→3p** (`wb_phase_up_window_enable`, Standard aus, nur mit Energie-Phasenpolitik): Trägt der Überschuss im 10-Minuten-Mittel das 3p-Minimum plus 15 % ohne Einbruch in den letzten 2 Minuten, schaltet eine laufende einphasige Ladung ohne Vorlauf und Export-Wh-Konto auf drei Phasen; eine neue Ladung mit dreiphasigem Fahrzeugprofil startet direkt dreiphasig. Der bisherige Weg über Vorlauf oder Export-Wh-Konto bleibt daneben wirksam. Eine Testanleitung steht in der [Wallbox-Dokumentation](doc/Native_Wallbox.md), Abschnitt „Experimentelles 10-min-Fenster 1p→3p“.
- **`PV + Akku bis Untergrenze`, `Sofort bis Preislimit`, `Akku bis Abfahrt`:** Bei offenem wbminSoC-Tor stützt der Speicher die Wallbox jetzt unabhängig von der Kurvenlage (Grund `wbminsoc_floor_open`) und lädt dabei weiter nach der Ladekurve. Unterhalb von `wbminsoc` verhalten sich diese Modi wie `PV-Kurve ruhig`.
- **Echte Messwertvalidität:** Fehlende, ungültige oder veraltete Wallbox-Messwerte liefern jetzt `null` statt einer echten Nullmessung `0` (`wb`/`wb2`, `wb_observation`/`wb2_observation`). Dashboard und Wallbox-Seite zeigen dafür „–“ beziehungsweise „unbekannt“ statt 0 W und kennzeichnen eine nur von der Box gemeldete statt gemessene Phasenzahl als „(gemeldet)“.
- **Haltezeit vereinheitlicht:** Die Sperre nach einem Schützwechsel gilt jetzt für jeden Wallbox-Typ gleich, auch am E3DC-Direktvertrag; das experimentelle 10-min-Fenster beginnt in dieser Sperre ebenfalls neu.

## Speicher

- **Speicher halten sperrt nur die Entladung:** Hält die Börsenpreis-Optimierung vorhandene Akkuenergie für spätere teure Stunden zurück, bleibt das Laden aus PV-Überschuss im Rahmen der Ladekurve jetzt frei. Bisher wurde während des Haltens auch das PV-Laden gesperrt und der Überschuss eingespeist.
- **Wärmepumpen-Brücke:** Führt ein Schutzwächter den Speicher gerade im Automatikbetrieb, überschreibt die Übersetzung einer Wärmepumpen-Freigabe diesen Zustand nicht mehr mit einer eigenen Speichervorgabe.
- **Eine Stellgröße je Regelkreis:** Der Laderahmen (`iFc`) ist die obere Stellgröße der Speicherladung, die Entladegrenze legt nur fest, wen der Speicher versorgen darf, und Verbraucher regeln ausschließlich am verbleibenden PV-Budget. In `PV + Akku bis Untergrenze` bleibt der Laderahmen dabei aktiv, statt den Speicher in den freien Automatikbetrieb zu schalten, damit auch ein großer Speicher nicht vorzeitig voll ist.
- **Flash-Schreibschutz erweitert:** Der AUTO-Laderahmen (`EMS_REQ_SET_POWER_SETTINGS`) wird jetzt wie ein möglicherweise dauerhaft gespeichertes Register behandelt: nur bei echter Änderung geschrieben, nicht schützende Änderungen höchstens alle 30 s, jeweils mit Rücklese-Bestätigung.
- **Backup-Prüfung gehärtet:** Die Manifest-Liste der Backup-Kodierungen muss jetzt genau zu den tatsächlich verwendeten Kodierungen der Dateieinträge passen; ein Backup mit widersprüchlicher Kodierungsliste gilt als ungültig.

## Wärmepumpe

- **Ausschalten und Grundzustand:** „Automatik darf steuern“ aus nimmt einen laufenden PV-Boost jetzt geordnet zurück – Heizung über SHI-Modus 0, Warmwasser über einen Reset auf die konfigurierte Untergrenze `ww_eco`. Weicht die Rückmeldung ab, wird die Rücknahme bis zu dreimal im 60-Sekunden-Abstand gesendet; bleibt der Grundzustand unbestätigt, erscheint auf der Wärmepumpenseite ein Alarm, der zusätzlich per Push gemeldet wird.
- **Wiedereinschaltsperre erweitert:** Sie gilt jetzt auch nach der schutzbedingten Rücknahme eines bereits ausgespielten PV-Auftrags, dann mindestens 10 Minuten, auch bei `wp_restart_block_min = 0`. Nach zwei Entzügen aus demselben Geräteschutzgrund bleibt der PV-Boost bis zum nächsten Tag gesperrt.
- **Robusterer Kanalbesitz nach Neustart:** Ein bei Storage bereits bestätigter Abschluss desselben Auftrags wird nach einem Neustart auch dann übernommen, wenn der SHI-Kanal inzwischen einer anderen Steuerung gehört oder die gesicherte Rückmeldung den Entzug nicht mehr enthält. Ein einmal bestätigter Entzug bleibt für denselben Auftrag bestätigt, auch wenn danach eine andere Steuerung (Preis-Boost, Pre-Dump, Preis-Pause) den Kanal wieder auf den externen Sollwert setzt.
- **SHI-Status lesen:** Der Status wird nur noch aus den belegten Registerbereichen gelesen; das bisherige Blocklesen, das manche Regler mit einem Modbus-Fehler (Exception 2) beantworten, entfällt.
- **Alleiniger Schreiber:** Nur der Energy Manager schreibt die SHI-Register, über genau einen Treiber und eine serialisierte Sitzung; andere Dienste und die Weboberfläche übergeben eigene Befehle als Auftrag an den Energy Manager.
- **Experimenteller Netzboost** (`price_boost_enable`, „Experimentellen Netzboost aktivieren“, Standard aus): Schaltet den vorhandenen Negativpreis-Boost für die Luxtronik frei. Bisher blieb diese Auswahl wirkungslos (reine Diagnose); jetzt kann die Wärmepumpe bei einem echten Negativpreisfenster, Wärmebedarf und einer aktuellen Zusage der Speicherregelung tatsächlich boosten. Günstige, aber positive Preisfenster lösen weiterhin keinen Boost aus. Eine Testanleitung steht in der [Luxtronik-Dokumentation](doc/Luxtronik.md), Abschnitt „Netzboost (experimentell)“.

## Webportal

- Die Kennzeichnung prognosebasierter Abschnitte der Ladekurve verwendet einen sauber definierten lokalen Tagesbeginn; die bisherige PHP-Warnung beim Laden der Live-Daten entfällt.

## Diagnose und Datenschutz

- **Pseudonymisiertes Diagnosepaket:** Das Diagnosepaket der Installationszentrale pseudonymisiert jetzt IP-Adressen, Hostname, MQTT-Topics, Fahrzeugnamen sowie Seriennummern von Speicher, Wallbox und Zähler, MAC-Adressen, RFID-Tags, Fahrzeug-IDs und FIN, Klimageräte-IDs und Anlagen-IDs von Tarif- und Prognosediensten; Kontonamen von Geräte- und Dienstkonten sowie Fahrzeugpositionen werden maskiert. Gleiche Kennungen erhalten in allen Paketen einer Anlage dasselbe Pseudonym, damit sich Pakete vergleichen lassen; der dafür nötige Schlüssel liegt ausschließlich lokal auf der Anlage und wird nie mitgeliefert. Modellbezeichnungen, Firmwarestände, Dienstnamen und Messwerte bleiben wie bisher enthalten, weil sie für die Fehlersuche wichtig sind; das Paket sollte vor dem Versenden trotzdem kurz geöffnet und geprüft werden.
- **Konfigurations-Download:** „Einstellungen ohne Zugangsdaten“ maskiert jetzt zusätzlich Standort- und RSCP-Zugangsdaten; er enthält weiterhin IP-Adressen und Gerätekennungen und ist deshalb nicht zum Teilen gedacht.

## High Availability

- Die Dokumentation stellt jetzt klar, dass Rolle und Partner eines HA-Knotens ausschließlich über den Installer eingerichtet werden (`e3dc-setup`, Hauptmenü „7) Expertenmenü“ → „49) High Availability (Cluster)“); das Rollenfeld im Config-Editor genügt dafür nicht. Import und Rollback behalten Rolle, Partner und Gerätenamen eines Knotens bei. Eine neue Tabelle in der [HA-Dokumentation](doc/High_Availability_Dokumentation.md) beschreibt den sicheren Weg für Ersatzhardware, einen ausgefallenen Partner sowie einen fehlenden oder beschädigten Rollenanker.

## API

- Der API-Schlüssel kann jetzt gleichwertig per `X-API-PIN` oder `Authorization: Bearer` gesendet werden; bisher wurde `Authorization: Bearer` mit HTTP `403` abgewiesen. Beide Wege teilen sich Prüfung und Sperre nach Fehlversuchen. Sendet ein Client beide Header, gilt der Wert aus `Authorization: Bearer`. **Achtung:** Ein vorgeschalteter Proxy oder Anmeldedienst, der einen eigenen `Authorization: Bearer`-Header durchreicht, löst dadurch bei jeder Anfrage einen Fehlversuch aus und kann die eigene Adresse sperren; dieser Header sollte deshalb nicht an E3DC-Control weitergereicht werden.

## Update

- **Platzprüfung in `/run`:** Vor dem Vollbackup und erneut unmittelbar vor dem Dienststopp prüft der Updater den freien Platz in `/run`. Sind dort weniger als 16 MB frei, bricht das Update mit `E3DC-UPD-RUN-SPACE-001` ab, bevor Dienste gestoppt oder Dateien ersetzt werden; knapp über der Reserve erscheint nur eine Warnung. Abhilfe bis zum nächsten Neustart: `sudo mount -o remount,size=384M /run`.
- npm-Abhängigkeiten optionaler Module wie der Matter-Bridge werden jetzt auf der Festplatte vorbereitet, nicht im heruntergeladenen Release unter `/run`; ein fehlgeschlagenes `systemctl daemon-reload` wird einmal automatisch wiederholt.
- Ein vor dem Update aktiver `piguard`-Watchdog, der noch ein anderes venv nutzt, wird nach dem bestätigten Start des Updates automatisch an das neue aktive venv gebunden; scheitert die Neubindung, rollt der Installer auf den vorherigen Watchdog-Zustand zurück und meldet eine Warnung, ohne die neue Version zurückzunehmen.

## Updatehinweise

- **Bare Metal:** Das Update wie gewohnt über **System Update** in der Weboberfläche starten. Eine Konfigurationsänderung ist nicht nötig, da alle neuen Schalter standardmäßig aus sind.
- **Docker:** Wie gewohnt über den Knopf **System Update** (mit eingerichtetem Watchtower) oder auf dem Host mit `sudo docker compose pull` und `sudo docker compose up -d`. Ein fester Pin in `.env` wird bewusst auf `v5.5.1` geändert.
- **Von 5.4.x:** Das Update führt direkt auf 5.5.1. Dafür gelten zusätzlich die Updatehinweise, die Konfigurationshinweise und die bekannten Einschränkungen von 5.5.0 weiter unten.

## Rückfall

Ein Rückfall auf 5.5.0a oder 5.5.0 hebt die in 5.5.1 geänderten Wallbox-, Wärmepumpen- und Diagnosekorrekturen wieder auf. Neu eingetragene experimentelle Schalter (`wb_phase_up_window_enable`, `price_boost_enable`) wirken nach dem Rückfall nicht mehr; ihre Werte bleiben in der Konfiguration erhalten und wirken nach einer erneuten Aktualisierung auf 5.5.1 wieder.

---

# E3DC-Control v5.5.0a

E3DC-Control 5.5.0a ist ein Sicherheitsupdate für die Web-PIN. Wallbox-,
Speicher-, Wärmepumpen- und Hardwarelogik entsprechen unverändert 5.5.0.

## Sicherheitskorrektur

- **Sperre auch für den API-Zugriff:** Die Sperre nach Fehlversuchen (5 falsche
  Versuche, danach 10 Minuten Sperre) gilt jetzt auch für den API-Zugriff per
  Header (`X-API-PIN`). Bisher ließ sich die PIN über diesen Header ohne Sperre
  durchprobieren. Während einer Sperre wird auch
  die richtige PIN abgewiesen.
- **Sperre je Client-Adresse:** Der Sperrschlüssel hängt nur noch von der
  Client-Adresse ab (IPv4-Adresse bzw. IPv6-/64-Netz). Ein wechselnder
  User-Agent umgeht die Sperre nicht mehr.
- **Client-Adresse hinter einem lokalen Tunnel:** `CF-Connecting-IP` wird nur
  bei Verbindungen von `127.0.0.1` bzw. `::1` berücksichtigt, also bei einem
  lokal angebundenen Tunnel; aus dem Netz kommende Anfragen können sich damit
  keine fremde Adresse geben.
- **Vollständige Zählung:** Parallele Anfragen können die Sperre nicht mehr
  überholen; Fehlversuche werden auch unter Last vollständig gezählt.

## Empfehlungen

- **Web-PIN:** Eine PIN mit mindestens 6 Zeichen verwenden; Buchstaben und
  Ziffern sind erlaubt. Eine kurze, rein numerische PIN ist deutlich leichter
  zu erraten.
- **Widgets und Skripte:** Die Sperre gilt je Client-Adresse. Ein Widget mit
  veralteter PIN sperrt deshalb auch die Browser-Anmeldung vom selben Gerät
  bzw. Netz. Nach einer PIN-Änderung zuerst alle Widgets und Skripte anpassen.
- **Weiterer lokaler Reverse-Proxy:** Wer auf demselben System zusätzlich einen
  anderen Reverse-Proxy betreibt, beachtet den Hinweis in der
  [API-Dokumentation](doc/API_Documentation.md), Abschnitt „Sperre nach
  Fehlversuchen“.

## Updatehinweise

- **Bare Metal:** Das Update wie gewohnt über **System Update** in der
  Weboberfläche starten. Eine Konfigurationsänderung ist nicht nötig.
- **Docker:** Von 5.5.0 aus wie gewohnt über den Knopf **System Update** (mit
  eingerichtetem Watchtower) oder auf dem Host mit `sudo docker compose pull`
  und `sudo docker compose up -d`. Ein fester Pin in `.env` wird bewusst auf
  `v5.5.0a` geändert.
- **Von 5.4.x:** Das Update führt direkt auf 5.5.0a. Dafür gelten die
  Updatehinweise, die Konfigurationshinweise und die bekannten Einschränkungen
  von 5.5.0 weiter unten.
- **Rückfall:** Ein Rückfall auf 5.5.0 oder älter hebt diese Korrektur wieder
  auf.

---

# E3DC-Control v5.5.0

Dieses Release bringt an der openWB Pro ein Startfenster und einen messbasierten einphasigen Stromdeckel, eine ruhigere und robustere Phasenumschaltung, ein Akku-Wh-Konto für die Wallbox-Stützung in `PV-Kurve ruhig`, zeitgerichtetes Netzladen des Speichers mit Ladeprofil, einen saisonalen Luxtronik-PV-Boost, die Bluelink-Anmeldung mit Benutzer und Passwort, einen optionalen, rein lesenden Zusatzwechselrichter und unter Docker den Update-Knopf über Watchtower. Bitte vor dem Update die Abschnitte „Updatehinweise“, „Konfiguration prüfen“ und „Bekannte Einschränkungen“ lesen.

## Wallbox

- **Startfenster openWB Pro:** Nach dem Anstecken bietet der Manager 6 A an und hält das Angebot mindestens `openwb_pro_start_hold_s` (Standard 180 s) ohne 0 A, auch wenn das Budget kurz einbricht. Nimmt das Fahrzeug nicht an, folgt je Wiederholzyklus (`openwb_pro_start_retry_cycle_s`, Standard 300 s) höchstens ein Weckimpuls; nach drei Zyklen bleibt das Angebot mit der Meldung „Fahrzeug lädt trotz Freigabe nicht“ stehen. Harte Gründe wie Nutzer-`Aus`, Hausanschlussgrenze oder das Ende eines geplanten Ladefensters beenden das Angebot weiterhin sofort. Nach einem Phasenwechsel ohne laufende Ladung läuft die Box wieder an, auch nach Force-Start, Aus/Ein, Ablauf der Wartefrist und Neustart des Wallbox-Managers; zur Ausnahme bei einem schon vor dem Wechsel angebotenen Startstrom siehe „Bekannte Einschränkungen“.
- **Einphasiger Stromdeckel openWB Pro:** Einphasiges Laden über 20 A ist möglich, wenn eine einphasige Obergrenze über 20 A eingetragen ist (`wb<n>_openwb_pro_1p_max_amp`, leer = 20 A), die Hausabsicherung ausdrücklich eingetragen ist (`grid_max_amps`), die Netzphase des Ladepunkts gesetzt ist (`wb<n>_grid_phase`) und die Zuordnung beim Laden automatisch nachgewiesen wurde. Der Deckel folgt dem Bezug je Netzphase aus dem E3DC-Wurzelzähler und einem Schieflast-Wächter (`grid_pcc_imbalance_max_a`, Standard 20 A). Fehlt eine Voraussetzung oder ist eine Messung älter als 10 s, gilt weiterhin 20 A.
- **Einphasige Fahrzeuge an der openWB Pro:** Ist ein Fahrzeug mit einer Phase hinterlegt, schaltet der Manager die Phasen der Box nicht mehr um (bisher vor dem Start auf eine Phase); die Box behält ihre Einstellung. Mindestleistung und Budget richten sich nach dem Fahrzeug (1,38 kW), der einphasige Stromdeckel nach den gemessenen Phasen. Im Fahrzeugprofil deshalb die tatsächliche Phasenzahl eintragen: Ein dreiphasiges Fahrzeug mit einphasigem Profil lädt an einer Box im 3p-Modus dreiphasig und stoppt ohne ausreichendes Budget nach kurzer Zeit.
- **Phasenwechsel:** An der openWB Pro schaltet der Abstieg von drei auf eine Phase erst nach 480 s dauerhaft zu wenig Budget (bisher 60 s); Schutzgründe verkürzen auf 60 s. An der openWB Pro und bei eingeschalteter E3DC-Direktphasensteuerung bewertet die Hochschaltung den Überschuss gegen einen Referenzstrom aus dreiphasigem Mindeststrom plus Puffer (an der openWB Pro etwa 20 A), wartet also nicht auf den höheren einphasigen Deckel, und schaltet nach einem Vorlauf von 60 s oder mit vollem Export-Wh-Konto (120 Wh). Kurze Wolkenlücken setzen den Vorlauf dort nicht mehr zurück, und das Startfenster hält eine fällige Hochschaltung nicht mehr auf.
- **Akku-Wh-Konto in `PV-Kurve ruhig`:** Der Hausspeicher stützt eine laufende Ladung nur mit 0,5 % der Speicherkapazität (mindestens 50 Wh, `wb_curve_floor_support_wh`). Danach endet die Stützung über Absenken, Phasenwechsel und Stopp; ein neuer Start in derselben Stecksession folgt erst, wenn PV-Überschuss die Mindestleistung 120 s lang deckt. In `PV + Akku bis Untergrenze` gilt dieses Kontingent nicht; dort stützt der Speicher wie bisher bis zur Untergrenze.
- **Hausakku-Untergrenze in `PV + Akku bis Untergrenze`:** Erreicht der Hausspeicher `wbminsoc` und trägt das PV-Budget der Wallbox die Mindestleistung der aktuellen Phasenzahl nicht, geht eine laufende Ladung direkt auf den Mindeststrom – ohne PV sofort, bei noch anliegender PV nach 20 s Bestätigung. Das Wh-Konto läuft danach genau einmal bis zu seiner Schwelle weiter (`wb_min_current_import_stop_wh`, Standard 40 Wh), dann stoppt die Ladung; eine dreiphasig ladende openWB Pro wechselt stattdessen auf eine Phase, wenn das PV-Budget das einphasige Minimum trägt. Bisher wurde an der Untergrenze schrittweise abgesenkt, und das Konto begann bei jeder Stufe neu. Die Akkustützung bleibt unterhalb der Untergrenze geschlossen und öffnet erst oberhalb der Untergrenze plus Hysterese; ein neuer Start in derselben Stecksession folgt wie nach jedem Kaskaden-Stopp erst, wenn PV-Überschuss die Mindestleistung 120 s lang deckt. Dasselbe gilt in `Sofort bis Preislimit` außerhalb eines Preis- oder Netzfensters.
- **Mehrere Ladepunkte:** Zuteilung und Phasenwahl richten sich nach dem Anteil des einzelnen Ladepunkts; eine reine PV-Ladung unterhalb ihrer Zuteilung läuft mit Mindeststrom weiter, statt zwischen Stopp und Start zu pendeln.
- **Bedienung:** „Netz erlaubt + Fertig bis“ ist mit bestätigtem Fahrzeug-SoC an den Ladeplan gebunden. Manuelle Ladepläne mit fester Startuhrzeit können täglich wiederholt werden. Die Phasenzahl eines Fahrzeugprofils ist auf der Wallbox-Seite änderbar; ein fehlgeschlagenes Speichern nennt den Grund.

## Speicher und Netzladen

- **Zeitgerichtetes Netzladen:** Der Netzladebedarf reicht bis zum nächsten nutzbaren günstigen Preisfenster. Erwartete PV wird zuerst angerechnet, aus dem Netz wird nur der Rest am Ende des Fensters geladen, und ein erreichtes Ziel löst im selben Fenster keinen zweiten Netzladestart aus. Der Speicher wird damit nur so weit aus dem Netz geladen, wie es bis zum nächsten günstigen Fenster nötig ist.
- **Ladeprofil:** Wirtschaftlich, Ausgeglichen, Komfort oder Eigene Einstellungen (`market_charge_profile`). Komfort lädt im Preisfenster bis „Speicher max.“, solange der Preis unter dem Komfort-Preislimit liegt (`market_price_limit_ct`, leer = Mittelpreis des Tarifs). Beim Update wird das Profil ohne Verhaltensänderung aus den bisherigen Werten gesetzt.
- **Ruhiges Halten:** Der Netzladevertrag gilt bis zum Fensterende; das Halten des Speichers wird über Viertelstundengrenzen überbrückt, statt kurz in den Automatikbetrieb zu fallen. Unterhalb des Notstrom-Reservebodens bleibt das Ladeziel konstant.
- **Später Vollstand nur mit Grund:** In „Prognose auf 100%“ wird 100 % kurz vor dem PV-Ende nur noch bei bindendem Einspeiselimit, Abregeldruck, Direktvermarktung oder Pre-Dump geplant; sonst geht PV-Überschuss am Mittag zuverlässiger in den Speicher.
- **DC-first mit Zusatz-Wechselrichter:** Kurze Einbrüche des E3/DC-PV-Angebots überbrückt der Laderahmen bis zu 600 s. Liefert der Zusatz-Wechselrichter Leistung, bleibt es beim sofortigen Kappen. Ausnahme bei gefährdetem Ladeziel (Rückstand unter der Korridor-Untergrenze, Abendziel-Rückstand, spätester Ladebeginn erreicht oder harter Kurvenanker verfehlt): Dann bleiben Halten und Freigabe auch bei Leistung des Zusatz-Wechselrichters wirksam, und der Speicher kann aus Zusatz-AC-PV laden – aber nur, solange das E3/DC-PV-Angebot unter der Einschaltschwelle liegt. Liefert die E3/DC-PV mehr, begrenzt der Laderahmen die Ladung weiter auf die E3/DC-PV-Leistung.
- **Ruhigere Ladegrenze:** Im Kurvenladebetrieb schreibt der Manager nicht schützende Änderungen der AUTO-Ladegrenze höchstens alle 30 s. Schützende Absenkungen (etwa 0-W-Halt, Kurve oberhalb, Planwert 0) wirken sofort, ebenso die Freigabe bei Netzbezug und eine Öffnung nahe der Einspeisegrenze. Abregelung und Einspeisegrenze, Direktvermarktung, eine ladende Wallbox in `PV-Kurve ruhig` und die Zielkorridor-Schnellladung führen die Ladegrenze wie bisher in beide Richtungen ohne Wartezeit. Innerhalb von 4,5 s nach einem eigenen, per Rücklesen bestätigten Schreibvorgang löst ein älterer Live-Wert, der noch den vorherigen Wert zeigt, keinen zweiten Schreibvorgang mit demselben Wert aus.

## Wärmepumpe

- **Luxtronik-PV-Boost:** Saisonkanäle (Winter Heizung und Warmwasser, Sommer Warmwasser), einstellbare Anlagenhysterese (`wp_pv_hz_hysteresis_k`, `wp_pv_ww_hysteresis_k`) und Wolkenüberbrückung (`wp_pv_boost_release_s`, Standard 300 s). Ein Verdichterstopp beendet den Boost nicht mehr.
- **Warmwasser sofort:** Der Knopf ist ein Nutzerbefehl, unabhängig vom PV-Überschuss. Er endet regulär mit erreichter Zieltemperatur; eine Quell-Erholungspause unterbricht ihn nicht mehr.
- Die Wärmepumpen-Seite zeigt den Warmwasser-Verdichter mit Ist- und Sollfrequenz; nach einem Geräteupdate werden neue Messwertkennungen automatisch zugeordnet.

## Fahrzeuge und Zusatzwechselrichter

- **Bluelink:** Die Anmeldung erfolgt mit Benutzer (E-Mail), Passwort, optionaler PIN und Marke; der bisherige Token entfällt. Fehlerursachen werden benannt; ein laufender Dienst ohne Zugangsdaten wartet, statt neu zu starten. Wurde die Anbindung bisher nur mit Token betrieben, bleibt sie nach dem Update aus, bis Benutzer und Passwort eingetragen sind.
- **Zusatzwechselrichter:** Ein Sungrow-String-Wechselrichter kann rein lesend per Modbus TCP angezeigt werden. Die Regelung nutzt weiterhin den E3DC-Messwert. Einzelheiten: [Zusatzwechselrichter](doc/Zusatzwechselrichter.md).

## Docker und Wartung

- **Update-Knopf:** Der Knopf **System Update** in der Weboberfläche und das **Auto-Update** im Config-Editor geben Watchtower das Signal, das neue Image zu laden und den Container neu zu erstellen. Einmalige Freischaltung mit Token; ohne Watchtower zeigt der Knopf die Host-Befehle.
- **Rechte im Container:** Der Konfigurationseditor speichert im Container auch unter „Weitere Parameter“; die Rechteprüfung verwendet ein eigenes Container-Modell.
- **Wartung:** Backups werden je Datei komprimiert, die RAM-Disk wächst auf 64 MB, alte Release-Umgebungen werden bereinigt, die Klima-Historie wird nach 90 Tagen bereinigt.

## Behoben

- Die Update-Prüfung der Weboberfläche meldete immer, GitHub sei nicht erreichbar; der Hinweis auf eine neue Version erscheint wieder.
- Die globalen Fahrzeugwerte unter „Fahrzeug und Ladeziel“ bleiben erhalten; bisher löschte die Konfigurationsbereinigung sie beim Containerstart sowie bei Reparatur, Installation und Rückfall.
- Der automatische SoC-Abruf, der Docker-Start des Bluelink-Dienstes und der Knopf „Fahrzeug aufwecken“ setzen jetzt Benutzer und Passwort voraus – wie die Anmeldung selbst.
- „Sofort bis Preislimit“ lässt sich an E3DC-, openWB- und go-e-Wallboxen wieder speichern.

Die vollständige Liste steht im [Changelog](CHANGELOG.md).

## Updatehinweise

**Bare Metal:** Das Update wie gewohnt über **System Update** in der Weboberfläche oder auf der Konsole mit `sudo /usr/local/sbin/e3dc-web-update-launcher` starten. Der Updater legt vorab ein verifiziertes Vollbackup an, vergrößert die eigene RAM-Disk von 32 auf 64 MB und startet die Kerndienste sowie die installierten Zusatzdienste neu. Updates bei beendeter Fahrzeugladung und ohne laufenden Phasenwechsel durchführen; eine laufende openWB-Pro-Ladung wird nach dem Neustart übernommen.

**Hinweis auf 5.5.0 in älteren Installationen:** Bare-Metal-Installationen mit 5.4.4c bis 5.4.6d zeigen den Hinweis auf 5.5.0 wegen eines Fehlers ihrer Update-Prüfung nicht an. Das Update lässt sich trotzdem wie beschrieben starten. Eine Docker-Installation mit 5.4.x zeigt grundsätzlich keinen Versionshinweis; ihre Weboberfläche nennt höchstens die Host-Befehle, und der Wechsel auf 5.5.0 läuft über den Host-Weg (siehe „Docker“).

**Docker:** Der Knopf **System Update** in der Weboberfläche (und das **Auto-Update** im Config-Editor) aktualisiert unter Docker ab 5.5.0 über Watchtower. Das Update von 5.4.x auf 5.5.0 selbst läuft noch über den Host-Weg; ab dem nächsten Release genügt der Knopf. Dafür auf dem Docker-Host im Compose-Ordner zuerst die Compose-Datei auf den Stand dieses Release bringen: Die unveränderte mitgelieferte `docker-compose.yml` mit benannten Volumes wird über einen aktualisierten Checkout oder eine neu bezogene Datei ersetzt. Eine Compose-Datei aus der Docker-Einrichtung des Installers bindet `./data` und `./logs` als Ordner ein und darf nicht durch die Vorlage ersetzt werden, weil der Container sonst mit leeren Volumes ohne Konfiguration startet. Dort sowie bei OMV- oder eigenen Dateien werden die Änderungen einzeln übertragen: beim E3DC-Dienst `E3DC_WATCHTOWER_API_URL` und `E3DC_WATCHTOWER_API_TOKEN` sowie ein Watchtower-Label, das `true` ergibt (ältere Dateien tragen `${E3DC_WATCHTOWER_ENABLE:-false}`; dann die Zeile wie in der Vorlage auf `${E3DC_WATCHTOWER_ENABLE:-true}` ändern), beim Watchtower-Dienst das Image `ghcr.io/nicholas-fedor/watchtower:1`, im Hostnetz-Betrieb `network_mode: host` und die `WATCHTOWER_HTTP_API_*`-Werte der Vorlage, ohne `WATCHTOWER_POLL_INTERVAL` und `DOCKER_API_VERSION`. Die vollständige Liste steht in der [Docker-Dokumentation](doc/Docker_Dokumentation.md) unter „Watchtower einmalig freischalten“. Einen festen Pin in `.env` bewusst auf `v5.5.0` ändern. Danach `sudo docker compose pull` und `sudo docker compose up -d` ausführen. Wer den Host-Helfer verwendet, aktualisiert zuerst den Helfer aus diesem Release und stoppt einen laufenden Watchtower vorher. Anschließend Watchtower einmalig freischalten, wie in der [Docker-Dokumentation](doc/Docker_Dokumentation.md) unter „Updates: Weboberfläche, Host und Watchtower“ beschrieben. Die neue Vorlage mountet die RAM-Disk mit 64 MB.

**System Update** aktualisiert nur Container, deren Image aus der Registry (`ghcr.io/a9xxx/install-e3dc-control`) gezogen wurde. Ein selbst gebautes Image wird von Watchtower nicht geprüft; dann gelten die Host-Befehle `docker compose pull` / `up -d` bzw. der eigene Build. Watchtower entfernt nach erfolgreichem Wechsel das alte Image (`WATCHTOWER_CLEANUP=true`); ein Rückfall zieht die gewünschte Version per Tag (`E3DC_IMAGE_TAG`) neu. Nach einem Watchtower-Wechsel erstellt ein späteres `docker compose up -d` den Container einmal neu (gleiches Image, Daten bleiben).

Vor dem Update benötigte Volumes bei gestopptem Container mit erhaltenen numerischen Eigentümern und Rechten sichern. Container-Neuerstellungen bei beendeter Fahrzeugladung durchführen.

## Konfiguration prüfen

1. **Hausabsicherung:** Für einphasiges Laden über 20 A an der openWB Pro `grid_max_amps` (und bei Bedarf `grid_wallbox_reserve_amps`) ausdrücklich eintragen, `wb<n>_grid_phase` je openWB Pro setzen und die einphasige Obergrenze `wb<n>_openwb_pro_1p_max_amp` auf den gewünschten Wert über 20 A setzen (leer = 20 A; der eingestellte Maximalstrom `wb<n>_max_amp` begrenzt zusätzlich). Der Nachweis der Zuordnung entsteht bei der ersten einphasigen Ladung. Wer den messbasierten Deckel nicht möchte, setzt `wb_pcc_phase_basis` auf `off`.
2. **Bluelink:** Benutzer (E-Mail), Passwort, gegebenenfalls PIN und Marke im Konfigurationseditor unter „Fahrzeug Integration (Bluelink)“ oder auf der Wallbox-Seite eintragen. Ohne diese Angaben bleibt die Fahrzeuganbindung inaktiv. Eine Zwei-Faktor-Anmeldung des Kontos wird nicht unterstützt.
3. **Ladeprofil:** Das Profil wird beim Update aus den bisherigen Werten gesetzt. Wer Marge oder Sicherheitskorrektur angepasst hatte, erhält „Eigene Einstellungen“ mit unveränderten Werten und kann danach ein anderes Profil wählen.
4. **Wärmepumpe im Hauswert:** `storage_home_wp_split` steht standardmäßig auf `auto`. Wer seine Messanordnung kennt, wählt fest `include` (Wärmepumpe im E3DC-Hauswert enthalten) oder `separate`.
5. **Fahrzeugprofile:** Für einphasige Fahrzeuge im Fahrzeugprofil die Phasenzahl 1 eintragen. Umgekehrt stoppt ein dreiphasiges Fahrzeug mit versehentlich einphasigem Profil an einer dreiphasig eingestellten Box ohne passendes Budget und fällt in derselben Stecksession nicht auf eine Phase zurück. Das Profil muss deshalb zur tatsächlichen Phasenzahl des Fahrzeugs passen.
6. **Zusatzwechselrichter:** Optional; ohne Einrichtung ändert sich nichts.

**Globale Fahrzeugwerte:** Eine Wallbox ohne eigene Ziel-Einstellungen folgt den globalen Fahrzeugwerten im Config-Editor, die die einfache Ansicht von Wallbox 1 mitschreibt. Auch die Abstimmung von Wärmepumpe und Fahrzeugladung (PV-Pause/Boost, Meldung „Ladeziel erreicht“) nutzt ohne laufende Ladesitzung diesen globalen Ziel-Ladestand. Diese Werte bleiben jetzt auch in Docker über Neustarts erhalten. Für ein eigenes Ziel an Wallbox 2 deren einfache Ansicht speichern.

Neue Einstellungen gelten mit ihren Standardwerten; bisher nur intern gelesene Schlüssel bleiben beim Update erhalten.

## Rückfall

**Docker:** Ein Rückfall auf 5.4.6d erfolgt auf dem Host mit `E3DC_IMAGE_TAG=v5.4.6d` in `.env` und `sudo docker compose up -d`; ein Rückfall auf ein älteres Root-Image bleibt dem Host-Helfer vorbehalten. Beim Rückfall auf 5.4.x entfernt die Konfigurationsbereinigung der älteren Version die in 5.5.0 neuen Einstellungen (u. a. Bluelink-Zugang, Zusatzwechselrichter, Marktprofil, neue Wallbox-Phasenparameter). Die beim Start angelegte Sicherung unter `data/config_backups/` enthält sie weiterhin; nach einer erneuten Aktualisierung auf 5.5.0 die Werte dort nachsehen und neu eintragen. Die Bluelink-Anbindung von 5.4.x benötigt ihren bisherigen Refresh-Token, den 5.5.0 aus der Konfiguration entfernt hat; er steht in der vor dieser Bereinigung angelegten Sicherung unter `data/config_backups/` und muss nach dem Rückfall wieder eingetragen werden. Automatische Sicherungen in diesem Ordner werden auf die 20 neuesten gekürzt; neue entstehen bei jedem Containerstart und beim Speichern im Konfigurationseditor. Die benötigte Sicherung deshalb rechtzeitig an einen anderen Ort kopieren: die mit dem Refresh-Token direkt nach dem Update auf 5.5.0, die mit den neuen Werten direkt nach dem Rückfall.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup (Installer-Hauptmenü `6) Backup erstellen / verwalten`). Es stellt Programmstand und Konfiguration von vor dem Update wieder her; unter 5.5.0 neu eingetragene Werte wie Bluelink-Zugang oder Zusatzwechselrichter sind darin nicht enthalten. Sicherungspunkte werden ab 5.5.0 je Datei komprimiert, Update-Backups ebenso wie manuell angelegte, und ältere Versionen lesen dieses Format nicht. Nach dem Rückfall auf 5.4.x lassen sich die unter 5.5.0 angelegten Sicherungspunkte deshalb erst nach einer erneuten Aktualisierung auf 5.5.0 wiederherstellen. Einzelheiten: [Rollback](doc/Rollback.md).

## Bekannte Einschränkungen

- Das Netzladen nach Preisfenstern erkennt günstige Zeiten über das günstigste Viertel des Tages. Hat ein Tarif nur ein kurzes günstiges Fenster (weniger als etwa 5–6 Stunden pro Tag), wird es nicht als Ladefenster erkannt, und der Speicher wird dort nicht aus dem Netz geladen. Tarife mit längeren Niedrigpreiszeiten (zum Beispiel Wärmepumpentarife mit zwei Fenstern oder HT/NT-Tarife mit langer Nachtzeit) sind nicht betroffen. Eine tarifbewusste Erkennung ist für eine Folgeversion geplant.
- E3DC efy und Multi Connect II behalten standardmäßig ihre herstellereigene Phasenwahl. Eine direkte externe Phasensteuerung ist nur als experimenteller, standardmäßig ausgeschalteter Schalter enthalten (`wb_e3dc_direct_phase_control_enable`). Er schreibt Geräteeinstellungen der Wallbox und ist nicht für den Dauerbetrieb empfohlen; die Konfigurationsprüfung warnt, solange er eingeschaltet ist.
- Bare-Metal-Installationen mit 5.4.4c bis 5.4.6d zeigen den Hinweis auf 5.5.0 wegen des Fehlers ihrer Update-Prüfung nicht an; unter Docker zeigt 5.4.x grundsätzlich keinen Versionshinweis (siehe Updatehinweise).
- Den einphasigen Stromdeckel mit Schieflast-Wächter (`grid_pcc_imbalance_max_a`) gibt es nur an der openWB Pro. An allen anderen Ladepunkten (E3DC, openWB, go-e) begrenzen beim einphasigen Laden weiterhin nur der eingestellte Maximalstrom (`wb<n>_max_amp`) und die Hausabsicherung. Wer die Unsymmetriegrenze seines Netzbetreibers (üblich 4,6 kVA ≙ 20 A je Außenleiter) einhalten muss und an einem solchen Ladepunkt einphasig lädt, stellt dort 20 A ein. Das begrenzt an diesem Ladepunkt auch das dreiphasige Laden, bei einer 32-A-Wallbox von 22 kW auf 13,8 kW.
- Der Schieflast-Wächter der openWB Pro bewertet die Differenz der Bezugsströme am Netzpunkt (Einspeisung zählt als 0 A), nicht die vorzeichenbehaftete Differenz der Phasenleistungen. Entlädt oder speist der Hausspeicher gleichmäßig über alle drei Phasen, kann eine openWB Pro mit einer einphasigen Grenze über 20 A nachts bis etwa 28–29 A und tagsüber je nach Einspeisung bis zur eingestellten Grenze laden; ohne jeden Ausgleich (leerer Akku, keine PV) bleibt es bei 20 A. Wer einphasig strikt bei 20 A bleiben muss, lässt `wb<n>_openwb_pro_1p_max_amp` leer (Standard 20 A). Ein schon unter 5.4.x eingetragener Wert über 20 A wirkt nach dem Update, sobald `grid_max_amps` und `wb<n>_grid_phase` eingetragen sind und die Phasenzuordnung beim Laden nachgewiesen wurde. Rückweg: `wb_pcc_phase_basis` auf `off` setzen (fest 20 A).
- An der openWB Pro kann eine Stecksession nach einem Phasenwechsel ohne laufende Ladung stehen bleiben: Wurde in dieser Stecksession schon vor dem Wechsel ein Startstrom angeboten und nimmt das Fahrzeug den Wiederanlauf nach dem Wechsel nicht an, bietet der Manager nach seinem eigenen Stopp (0 A) nicht von selbst erneut Strom an. Force-Start, ein Wechsel auf `Aus` und zurück oder Umstecken lösen diesen Zustand. Eine Korrektur ist für eine Folgeversion geplant.
- An der Hausakku-Untergrenze in `PV + Akku bis Untergrenze` können Absenkung und Stopp wie bisher länger dauern, wenn gleichzeitig ein kleiner, anhaltender Netzbezug ansteht oder mehrere Wallboxen in unterschiedlichen Modi laden; der Hausspeicher entlädt dann weiter unter die Untergrenze. Eine Korrektur ist für eine Folgeversion geplant.
- Wird in der Fahrzeugauswahl einer Wallbox ein automatisch erkannter Eintrag statt des gespeicherten Fahrzeugprofils gewählt (beide können denselben Namen tragen), rechnet der Fahrzeug-SoC nicht weiter hoch und bleibt auf dem letzten Wert stehen. Abhilfe: das gespeicherte Profil wählen und den Start-SoC neu setzen. Eine Korrektur folgt.
- Im Kurvenladebetrieb wird die Ladegrenze des Speichers weiterhin aus Messwerten nachgeführt. Nicht schützende Änderungen gehen höchstens alle 30 s an den E3DC, schützende Absenkungen und die Freigabe bei Netzbezug sofort. Bei wechselnder Bewölkung oder Last folgt die Ladegrenze dadurch verzögert, und einzelne Abschnitte speisen mehr ein. Abregelung und Führung an einer Einspeisegrenze, Direktvermarktung, eine ladende Wallbox in `PV-Kurve ruhig` und die Zielkorridor-Schnellladung schreiben wie bisher ohne Bremse in beide Richtungen; dort kann die Ladegrenze öfter wechseln. Eine ruhigere Führung ist für eine Folgeversion geplant.
- Bei eingeschalteter E3/DC-PV-Ladebegrenzung (`storage_dc_first_charge_limit_enable`) kann Leistung des Zusatz-Wechselrichters trotz Abendziel-Rückstand ins Netz gehen, weil der Laderahmen der E3/DC-PV folgt, sobald diese über der Einschaltschwelle liefert. Eine Korrektur ist für eine Folgeversion geplant.
- Der Watchdog (`piguard`) prüft beim Start die Python-Umgebung, mit der er eingerichtet wurde. Das Update richtet ihn nicht auf die neue Python-Umgebung um. Eine Python-Umgebung, die der Watchdog noch nutzt, löscht das Update deshalb nicht und meldet sie auch nicht als entfernbar. Startet `piguard` nach einem Update nicht, weil diese Umgebung fehlt, richtet `e3dc-setup` → Menü 15 „Watchdog & Telegram konfigurieren“ → „Komplett neu installieren / reparieren“ ihn auf die aktive Umgebung um. Das automatische Umrichten ist für eine Folgeversion geplant.

Weitere Einzelheiten: [Wallbox](doc/Native_Wallbox.md), [Speicher](doc/Speicher_Ladesteuerung_Ablauf.md), [Börsenpreis-Optimierung](doc/Boersenpreis_Optimierung.md), [Konfiguration und Regelung](doc/V4_Konfiguration_und_Regelung.md), [Luxtronik](doc/Luxtronik.md), [Fahrzeug-Integration](doc/Fahrzeug_Integration.md), [Zusatzwechselrichter](doc/Zusatzwechselrichter.md), [Docker](doc/Docker_Dokumentation.md), [Update](doc/Update.md) und [Rollback](doc/Rollback.md).
