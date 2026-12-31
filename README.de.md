[English](README.md) · **Deutsch** · [简体中文](README.zh-Hans.md) · [Handleiding (NL)](docs/guide/user-guide.nl.md)

# SAJ H2 Storage HEMS

Lokale Home-Assistant-Integration für **SAJ-Hybrid-Wechselrichter der Serie H2** mit SAJ-Hochvoltakku **B2** und das SAJ-All-in-One-System **HS2** (gleiche Akkumodule), über Modbus TCP – ohne Cloud, ohne Fremdbibliotheken. Sie funktioniert auch mit dem Speicher **Ampere.StoragePro (Ampere Storage Pro)** in der Ausführung mit SAJ-Wechselrichter. Verkauft hat ihn Energiekonzepte Deutschland (EKD, Leipzig); EKD hat nach Eröffnung des Insolvenzverfahrens am 1. Dezember 2026 den Geschäftsbetrieb eingestellt. Die Integration läuft lokal und braucht keinen Dienst des Anbieters.

![Schaubild](docs/images/system-house.de.svg)

**Auf einen Blick**

| | |
|---|---|
| Liest | alle Register des SAJ-H2-Protokolls: PV, Batterie/BMS, Netz, Energiezähler, Zähler, Einstellungen (≈ 450 Entitäten, die meisten standardmäßig deaktiviert) |
| Steuert (optional) | Lade-/Entladefenster, Grenzwerte, Betriebsart – Schreiben ist **aus**, bis du es einschaltest |
| Plant | Netzladen zu günstigen Tibber-Preisen, Füllen einer angehobenen Reserve, Halten der Ladung in Billigphasen, Solarverschiebung in die Mittagsspitze, Backup-Reserve für Dunkelflauten |
| Lernt | Tagesbilanz aus der Langzeitstatistik von Home Assistant (Nachtbedarf, Solarüberschuss, Tagestyp), mit Kalendern für Abwesenheit und Mehrbedarf; eine eigene Solarprognose, die ihre Quellen nach Genauigkeit gewichtet |
| Zeigt | acht Dashboard-Karten für PC und Handy, in fünf Sprachen, barrierearm (Apple HIG / WCAG AA) |
| Sprachen | Deutsch, Englisch, Niederländisch, vereinfachtes Chinesisch, Japanisch; alle anderen auf Englisch |

**Benutzerhandbuch** (System, Einstellungen, erwartetes Verhalten, Konzept): [docs/guide/user-guide.de.md](docs/guide/user-guide.de.md) – in Home Assistant über den **?**-Knopf jeder Karte. Offene Feldtests: [Anhang A](docs/guide/user-guide.de.md#12-anhang-a--feldtests-offene-tests).

Alles, was den Wechselrichter verändert, **plant standardmäßig nur**: Du siehst zuerst, was passieren würde, und schaltest die Steuerung ein, wenn du ihr vertraust.

---

## Inhalt
1. [Karten](#karten)
2. [Voraussetzungen](#voraussetzungen)
3. [Installation](#installation)
4. [Einrichtung](#einrichtung)
5. [Funktionen](#funktionen) – Übersicht · Netzladen · Solarverschiebung · Tagesbilanz · Neu anlernen · Backup-Reserve und Prognose-Eingang · eigene Solarprognose · Uhrzeit · Batteriezustand · Registerzugriff
6. [Sicherheit und Parallelbetrieb mit KiwiGrid/EKD](#sicherheit-und-parallelbetrieb-mit-kiwigridekd)
7. [Sprachen und Barrierefreiheit](#sprachen-und-barrierefreiheit)
8. [Aktualisieren](#aktualisieren)
9. [Fehlersuche](#fehlersuche)
10. [Entwicklung](#entwicklung)
11. [Lizenz und Dank](#lizenz-und-dank)

---

## Karten

Die Integration legt ihr eigenes Dashboard **PV-Anlage** in der Seitenleiste an (fünf Reiter: Übersicht, Parametrierung, Solarverschiebung, Solarprognose, Wartung; vorn die Gesamtsystem-Karte). Eigene Änderungen bleiben; die Aktion `ampere_modbus.rebuild_dashboard` setzt es zurück. Dasselbe Layout liegt in [`dashboards/pv-anlage.yaml`](dashboards/pv-anlage.yaml) zum Einfügen von Hand (⋮ → *Bearbeiten* → ⋮ → *Raw-Konfigurationseditor*). Die Screenshots zeigen Demodaten.

| Karte | PC | Handy |
|---|---|---|
| Solarprognose `ampere-solar-card` | ![](docs/images/solar-card-desktop.de.png) | ![](docs/images/solar-card-phone.de.png) |
| Übersicht `ampere-overview-card` | ![](docs/images/overview-card-desktop.de.png) | ![](docs/images/overview-card-phone.de.png) |
| Netzladen `ampere-grid-charge-card` | ![](docs/images/grid-charge-card-desktop.de.png) | ![](docs/images/grid-charge-card-phone.de.png) |
| Solarverschiebung `ampere-shift-card` | ![](docs/images/shift-card-desktop.de.png) | ![](docs/images/shift-card-phone.de.png) |
| Tagesbilanz `ampere-balance-card` | ![](docs/images/balance-card-desktop.de.png) | ![](docs/images/balance-card-phone.de.png) |
| Batteriezustand `ampere-battery-card` | ![](docs/images/battery-card-desktop.de.png) | ![](docs/images/battery-card-phone.de.png) |
| Uhrzeit Wechselrichter `ampere-clock-card` | ![](docs/images/clock-card-desktop.de.png) | ![](docs/images/clock-card-phone.de.png) |

Die Karten gehören zur Integration und werden beim Start automatisch als Dashboard-Ressourcen eingetragen (Einstellungen → Dashboards → Ressourcen). Jede Karte findet ihren Sensor selbst; alle Optionen sind optional:

```yaml
type: custom:ampere-grid-charge-card   # außerdem: ampere-overview-card, ampere-shift-card,
title: Netzladen                       #           ampere-balance-card, ampere-battery-card, ampere-clock-card
# entity: sensor.<gerät>_netzladen_plan
# hours: 36            (Netzladen: sichtbarer Preiszeitraum)
# history_hours: 48    (Netzladen: Verlauf Reserve/Dunkelflaute)
# days: 21             (Tagesbilanz: gezeigte Tage, max. 28)
# history_days: 30     (Batterie: Verlauf SOH/Temperatur)
# events: 8            (Übersicht: Ereignisse vor „Alle anzeigen“; hours: 12/24/48 = Startzeitraum, Standard 24)
```

## Voraussetzungen

- Home Assistant 2025.1 oder neuer (Testumgebung 2026.2; im täglichen Einsatz auf der aktuellen Version).
- SAJ-Wechselrichter H2 oder HS2 (auch im Ampere.StoragePro), per Modbus TCP erreichbar (Port 502, Unit-ID meist 2) – direkt oder über das SAJ-Kommunikationsmodul.
- Nicht jeder Ampere-Speicher ist SAJ-Technik: Der ältere **Ampere.Storage** (Hersteller SolarMax) wird nicht unterstützt. Beim neueren Ampere.StoragePro E3 passen die Datenblattwerte nicht zu H2 und B2; hier auf dem Typenschild prüfen, ob ein SAJ-Wechselrichter verbaut ist.
- Optional: die **Tibber**-Integration (Preise fürs Netzladen), ein Kalender für Abwesenheiten (z. B. *Lokaler Kalender*), ein PV-Prognose-Sensor oder ein eigenes Prognosemodell.
- Keine Python-Pakete: Modbus-Client und gesamte Logik nutzen nur die Python-Standardbibliothek.

## Installation

**Marketplace (früher HACS)**
1. Marketplace → ⋮ → *Benutzerdefinierte Repositories* → `https://github.com/copperowl-at-dusk/SAJH2StorageHEMS` als *Integration* hinzufügen.
2. *SAJ H2 Storage HEMS* installieren (für Betas beim Herunterladen die Beta-Version wählen).
3. Home Assistant neu starten.

**Manuell**: `custom_components/ampere_modbus` nach `<config>/custom_components/ampere_modbus` kopieren und neu starten.

Nach einem Update den Browser einmal neu laden und in den Einstellungen der Companion-App den Frontend-Cache zurücksetzen, damit die neuen Karten geladen werden.

## Einrichtung

Einstellungen → Geräte & Dienste → *Integration hinzufügen* → **SAJ H2 Storage HEMS**. Dieselben Felder gibt es später unter *Konfigurieren*.

| Feld | Bedeutung | Standard |
|---|---|---|
| Name | Gerätename, Präfix der Entitätsnamen | SAJ H2 |
| IP-Adresse, Modbus-TCP-Port, Unit-ID | Verbindung zum Wechselrichter | –, 502, 2 |
| Abfrageintervall | Sekunden zwischen zwei Abfragen | 15 |
| Batteriekapazität, Wechselrichterleistung | genutzt, wenn der Wechselrichter sie nicht meldet (Kapazität aus Spannung × Ah, Nennleistung) | 16 kWh, 6 kW |
| PV-Leistung | PV-Nennleistung; die Einspeisegrenze der Solarverschiebung ist ein Prozentsatz davon | 8 kW |
| Alle Register lesen | erweiterte Registertabelle (gestaffelt, KiwiGrid-verträglich) | ein |
| **Schreiben erlauben** | Betriebsregister dürfen geschrieben werden | **aus** |
| Expertenmodus | zusätzlich Expertenregister schreibbar | aus |
| **Schreiben nur durch Administratoren** | Nutzer ohne Admin-Rechte können alles sehen, aber nichts ändern, was in den Wechselrichter schreibt; Automationen sind nicht betroffen | **an** |
| Tibber-Zuhause | Spitzname des Tibber-Zuhauses (leer = erstes) | – |
| PV-Prognose-Sensor | optionaler Sensor in kWh (z. B. Rest heute) | – |
| Abwesenheitskalender | Kalender, dessen Termine Abwesenheiten markieren | – |
| Kalender Mehrbedarfe | Kalender, dessen Termine Zeiten mit mehr Verbrauch markieren (Feiern, Vorbereitung); der Mehrbedarf wird gelernt | – |

Die Solarprognose hat eigene Schritte im Optionsmenü (siehe unten).

Die Felder *PV-Einspeisegrenze*, *Grundlast*, *Verfügbare flexible Last*, *Max. Speicher-Ladeleistung* und *Sicherheitsreserve Abregelung* werden gespeichert, aber noch nicht genutzt (vorgesehen für spätere Steuerfunktionen). Die Solarverschiebung nutzt ihre eigene Zahl-Entität *Solarverschiebung Einspeisegrenze* (Standard 60 %, 30–100 %).

## Funktionen

### Übersicht: wann, wie und warum
Die Karte `ampere-overview-card` zeigt alles auf einem Blick:
- **Jetzt**: was der Speicher tut (lädt aus dem Netz oder mit Solarstrom, entlädt, ruht) und die aktuelle Begründung von Netzladen und Solarverschiebung.
- **Diagramm (12 / 24 / 48 h)**: PV, Haus, Batterie (+ Laden / − Entladen) und Netz (+ Bezug / − Einspeisung) in kW, darunter der Ladezustand. Netzladefenster und Bremsphasen der Solarverschiebung sind hinterlegt, Entscheidungen markiert. Antippen oder Überfahren zeigt die Werte und den gerade gültigen Grund.
- **Frühere Zeiträume**: ◀ und ▶ blättern um einen Zeitraum, das Datumsfeld springt zu einem Tag, „Jetzt“ zurück zur Live-Ansicht. Für Zeiträume ohne Detailwerte (Home Assistant hält sie standardmäßig 10 Tage) zeigt die Karte Stundenwerte aus der Langzeitstatistik. Dieselbe Navigation haben der SOH-/Temperaturverlauf der Batteriekarte (Schritt 30 Tage) und der Verlauf von Backup-Reserve und Dunkelflaute in der Netzladekarte (Schritt 48 h, frühere Zeiträume ohne Prognose). In der Solarkarte blättert man tageweise durch die letzten 30 Tage: gemessene Leistung gegen die damalige Prognose vom Vortag und die einzelnen Anbieter.
- **Summen für den Zeitraum**: geladen (mit geschätztem Anteil aus dem Netz), entladen, Bezug, Einspeisung, PV-Erzeugung.
- **Ereignisse mit Begründung**: Jede Entscheidung landet in einem Aktivitätsprotokoll (7 Tage, übersteht Neustarts): Netzladen gestartet, angepasst oder beendet (Preis, Schwelle, fehlende Energie), Tagesentscheidung der Solarverschiebung, Bremse und Freigabe mit Grund, Lernschritte, Übernahme durch ein anderes System, Probleme, Neustarts und Neu-Anlernen.
- **Protokoll mit drei Detailstufen** (eigener Tab): Stufe 1 Ergebnisse, Stufe 2 mit Begründung, Stufe 3 zusätzlich mit allen Variablen und Zwischenergebnissen der Entscheidung. Der automatische Ziel-Ladezustand nennt bei jeder Änderung seinen Grund.

Neue Entitäten: *Aktivitätsprotokoll* (Zeit des letzten Ereignisses) und vier Fluss-Sensoren mit Vorzeichen: *PV-Leistung (Übersicht)*, *Batterieleistung (+ Laden / − Entladen)*, *Netzleistung (+ Bezug / − Einspeisung)* und *Hausverbrauch*. Die Kurven beginnen mit der Installation von 2.1, weil die Fluss-Sensoren erst ab dann aufgezeichnet werden.

### Netzladen nach Strompreis
Lädt den Speicher aus dem Netz, wenn Strom günstig ist (Preise aus der Tibber-Aktion `tibber.get_prices`, Stunden- oder Viertelstundenpreise).

- **Aus** · **Preisgrenze** – nur Intervalle bis zur eigenen Grenze · **Automatisch** – nur Intervalle, die deutlich günstiger sind als die teuren Stunden danach: Preis ≤ 75-%-Quantil der späteren Preise × Wirkungsgrad − Mindestabstand.
- Geplant wird nur so viel Energie, wie bis zum Ziel-Ladezustand fehlt, in den günstigsten Intervallen; eine PV-Prognose senkt das Ziel.
- **Standardmäßig nur Planung.** Mit dem Schalter *Netzladen Steuerung* (und *Schreiben erlauben*) wird der laufende Block in **Ladefenster 7** geschrieben, nur für den heutigen Wochentag; Fenster 1–6 bleiben unberührt. Maske (0x3604), Betriebsart (0x3647) und Betrieb außerhalb der Fenster (0x365F) werden vor jeder Änderung frisch gelesen und danach sowie beim Beenden von Home Assistant zurückgesetzt.
- Überschreibt ein anderes System diese Werte, schaltet sich die Steuerung selbst ab. Weicht die Uhr des Wechselrichters mehr als 3 Minuten ab, wird kein Fenster gesetzt.

**Automatischer Ziel-Ladezustand, Fehlladung und Kostenmaßstab** – das Ziel kommt aus der Prognose (der Regler wird zum Höchstwert). Die Integration misst täglich die **Fehlladung** (nachts aus dem Netz geladen, am Tag darauf PV bei vollem Speicher eingespeist) und passt die Vorsicht langsam und begrenzt an. Mit eingetragener **Einspeisevergütung** wählt sie das günstigste Ziel: Netzladen gegen spätere teure Stunden und gegen PV, die sonst nur vergütet würde. Details: [Handbuch 4.1](docs/guide/user-guide.de.md#41-netzladen-nach-strompreis).

**Vorausschauend laden (optional, Schalter *Netzladen vorausschauend*)** – statt nur die Lücke zum Ziel-Ladezustand von *jetzt* zu füllen, rechnet die Planung den Ladezustand in 15-Minuten-Schritten bis zum Ende der bekannten Preise voraus:
- Verbrauch je Tagesstunde aus der Langzeitstatistik (Mittel der letzten 14 Tage zu Hause, Abwesenheitstage getrennt) plus *Verbrauchszuschlag* (Standard 10 %); PV aus der Prognose-Schnittstelle, sonst Mittel der letzten 7 Tage; der Speicher entlädt bis zur Entladegrenze netzparallel (0x3644);
- sie sieht, wann der Speicher leer würde und wie viel dann aus dem Netz käme;
- benachbarte günstige Intervalle werden als Block bewertet: Geladen wird nur, wenn der später vermiedene Netzbezug zu den späteren Preisen mehr wert ist als die Ladekosten plus Mindestabstand je gekaufter kWh (im Modus *Preisgrenze* ohne Mindestabstand). Energie, die am Ende der bekannten Preise im Speicher bleibt, zählt zum günstigsten bekannten Preis. Der Ziel-Ladezustand bleibt die Obergrenze; ein laufendes Fenster, dessen Ende sich um bis zu 15 Minuten verschiebt, wird nicht neu geschrieben.
- Ohne gelerntes Profil (weniger als 3 vollständige Tage) gilt das Ziel-Laden, die Karte sagt das. Die Karte zeigt den vorhergesagten Ladezustand mit und ohne Plan und den Zeitpunkt, an dem der Speicher leer wäre.

**Reserve füllen** (Schalter *Netzladen Reserve füllen*, Standard an): Wird die Reserve (0x3644) über den Ladezustand angehoben, lädt die Planung die fehlende Energie innerhalb von *Reserve erreichen in* Stunden (Standard 12 h) in den günstigsten bekannten Intervallen, unabhängig vom Preis; optional mit Höchstpreis. Das Fenster endet, sobald die Reserve erreicht ist.

**Halten in Billigphasen** (Schalter *Netzladen Halten in Billigphasen*, vorausschauend, Standard an): In günstigen Intervallen behält der Speicher seine Ladung und das Haus läuft über das Netz, aber nur, wenn die Vorhersage zeigt, dass die Energie später teureren Netzstrom ersetzt. Umsetzung als Ladefenster 7 mit 1 % Leistung; es endet im Wechselrichter von selbst.

**Nachvollziehbare Schwellen**: Jedes Intervall hat seine eigene „lohnt bis“-Grenze (75-%-Quantil der Preise *danach* × Wirkungsgrad − Mindestabstand). Die Karte zeichnet sie als Stufenlinie, markiert Intervalle unter ihrer eigenen Schwelle und nennt das Kriterium am günstigsten kommenden Intervall, z. B. „Intervall 03:30: 18,5 ct – lohnt bis 23,4 ct, also 4,9 ct Vorteil“ (das nächste geplante Intervall, sonst das, dem am wenigsten fehlt).

### Solarverschiebung
An Tagen mit viel Solarüberschuss lädt der Speicher morgens gebremst und nimmt die Mittagsspitze auf – die Einspeisespitze sinkt, der Speicher wird trotzdem voll. Eine Stundenprognose ist nicht nötig.

- Verschoben wird nur, wenn der 7-Tage-Tagestyp *Überschuss* ist und der mittlere Überschuss ≥ 1,5 × freie Speicherkapazität beträgt.
- Geplante Freigabe: Mitte des gelernten PV-Fensters − 90 min + gelernter Versatz, begrenzt auf PV-Beginn + 1 h … min(späteste Freigabe, PV-Ende − 3 h).
- Vorzeitige Freigabe, wenn die Einspeisung die Einspeisegrenze erreicht, wenn der Speicher zurückfällt oder wenn Netzladen läuft.
- Lernen: mehr als 3 h vor PV-Ende voll → nächstes Mal 30 min später; nicht voll → 60 min früher (Grenze ±180 min).
- Mit eingeschalteter Steuerung wird die Ladeleistungsgrenze 0x364D während der Bremsphase auf die Bremsleistung gesetzt und danach zurückgestellt (höchstens zwei Schreibvorgänge am Tag).
- Feldtest: Das SAJ-Protokoll nennt nicht, auf welche Nennleistung sich der Prozentwert von 0x364D bezieht; die Bremsleistung wird mit der Nennleistung des Wechselrichters umgerechnet. Einmal die eingestellte Bremse mit der gemessenen Batterieleistung vergleichen.

### Tagesbilanz und Abwesenheitskalender
Stündlich liest die Integration die Langzeitstatistik ihrer eigenen Energiezähler und bildet Tagesbilanzen – vergangene Wochen stehen sofort zur Verfügung.

- Tag = Stunden mit PV ≥ 0,05 kWh (keine Sonnenaufgangstabellen; Jahreszeit, Verschattung und Zeitumstellung sind abgedeckt).
- Nachtbedarf = Hausverbrauch vom PV-Ende bis zum nächsten PV-Beginn; Solarüberschuss = Einspeisung + Batterieladung in den PV-Stunden ohne Netzladung.
- Tagestyp aus 7-Tage-Mitteln: Überschuss (≥ 1,5 × Nachtbedarf), knapp, Defizit, Dunkelflaute (Überschuss < 20 % des Nachtbedarfs).
- Ein Tag gilt als *abwesend*, wenn ein Termin des Abwesenheitskalenders mindestens die Hälfte seiner Nacht abdeckt; abwesende Tage werden getrennt gelernt.
- **Bleibt über Neustarts erhalten:** Die gelernten Tage werden gespeichert und nach einem Neustart sofort angezeigt; findet die erste Auswertung noch keine Statistik, bleiben sie stehen.

### Neu anlernen und Selbstreparatur
Beide Lernmodule können neu beginnen:

- **Von Hand:** Knopf *Tagesbilanz neu anlernen* (alle Tage verwerfen, Statistik neu auswerten) und *Solarverschiebung Lernstand zurücksetzen* (gelernten Versatz, Verlauf und die heutige Entscheidung löschen, aus der aktuellen Tagesbilanz neu entscheiden; eine laufende Bremse wird vorher gelöst, Einstellungen bleiben). Beide Karten bieten den Knopf unten mit Rückfrage an und zeigen, wann und wie zuletzt neu angelernt wurde.
- **Automatisch:** Beim Start wird der gespeicherte Lernstand geprüft (nur abgeschlossene Tage, plausible Energien und Zeiten, Versatz innerhalb ±180 min, gültiger Tageszustand). Kaputte oder unplausible Daten werden verworfen und neu ausgewertet, statt die Einrichtung abstürzen zu lassen; fehlgeschlagene oder leere Auswertungen werden nach 5 Minuten wiederholt.

### Backup-Reserve und Prognose-Eingang
- Sensor *Backup-Reserve* (kWh) = (Entladegrenze netzparallel 0x3644 − Inselgrenze 0x3645) × Kapazität, als Echtzeitwert aufgezeichnet. Vorschau: Erreicht die Dunkelflaute-Wahrscheinlichkeit die Schwelle (Zahl *Dunkelflaute-Schwelle*, Standard 50 %), wird die Reserve für 12 Stunden des gelernten Nachtverbrauchs × 1,2 gezeigt (nur Vorschau, noch kein Schreiben).
- **Reserve von Hand** (bis die Automatik schreibt): Schalter *Backup-Reserve automatisch* aus und *Backup-Reserve manuell* einstellen (Entladegrenze netzparallel in %, die Karte zeigt die kWh). Die Integration schreibt 0x3644 (braucht *Schreiben erlauben*), prüft die Ladezustandsregeln (> Inselgrenze + 5, < Ladegrenze − 5) und schreibt nach 10 Minuten neu, wenn etwas anderes den Wert ändert (bei weiteren Änderungen in doppelt so langen Abständen bis 6 h) (KiwiGrid-/EKD-HEMS abschalten). Zurück auf automatisch bleibt der Wert im Wechselrichter, wie er ist.
- Ein äußerer Regelkreis kann PV-Prognose und Dunkelflaute-Wahrscheinlichkeit liefern (15-Minuten-Reihen, bis zwei Tage, 36 h gültig):

```yaml
action: ampere_modbus.set_forecast
data:
  start: "2026-12-28T00:00:00+01:00"   # Beginn des ersten Intervalls, mit Zeitzone
  step_minutes: 15
  pv_kw: [0, 0, 0.3, 1.2]              # mittlere PV-Leistung je Intervall in kW
  dunkelflaute: [0.2, 0.2, 0.4, 0.7]   # Wahrscheinlichkeit je Intervall, 0 … 1
  source: "mein Modell"
```

Bei mehreren Wechselrichtern wählt `config_entry_id` einen aus (Standard: alle). Die Antwort nennt die übernommenen Werte, Beginn und Ende. Von außerhalb: `POST /api/services/ampere_modbus/set_forecast?return_response` mit einem langlebigen Zugriffstoken. Ungültige Daten werden mit einer Meldung abgelehnt, die das Feld nennt.

Sensoren *PV-Prognose 24 h* (kWh) und *Dunkelflaute-Wahrscheinlichkeit* (% des laufenden Intervalls; Höchstwerte 24/48 h und die Zeitreihe in den Attributen). Netzladen nutzt diese PV-Prognose vorrangig vor dem optionalen Prognose-Sensor.

### Eigene Solarprognose (optional)
Die Optionen öffnen sich als Menü: *Verbindung, Anlage und Netzladen*, *Solarprognose* und *Solcast hinzufügen*. Jeder Teil wird für sich gespeichert – die Prognose arbeitet ab der ersten Quelle, weitere Quellen folgen Schritt für Schritt:

1. **Solarprognose**: einschalten, Modulneigung und -ausrichtung eintragen (0 = Süd, −90 = Ost, 90 = West), Open-Meteo und/oder Forecast.Solar wählen (ohne Konto). Eine Quelle genügt – nach dem Speichern arbeitet die Prognose. Ein letzter Schalter trägt diese Prognose im Feld *PV-Prognose-Sensor* ein (nur Ersatz für die 24-h-Summe; das Netzladen nutzt die Zeitreihe direkt).
2. **Solcast hinzufügen** (optional, später): Der Assistent nennt die Schritte zum kostenlosen Hobbyist-Konto, prüft den API-Schlüssel sofort und listet die Dachflächen des Kontos zur Auswahl. Ein leerer Schlüssel entfernt Solcast.

Jede Quelle zeigt eine **Statusampel**: grün = aktuell, gelb = nicht aktuell (Prognose reicht noch ≥ 6 h voraus, letzter Erfolg < 24 h – wird weiter genutzt), rot = nicht abrufbar (wird nicht genutzt), grau = aus. Nur grüne und gelbe Quellen gehen in die Metaprognose und die Gewichte ein.

Die Integration erstellt eine eigene PV-Prognose für 48 Stunden in 15-Minuten-Schritten und lernt, wie gut jede Quelle ist:

- **Quellen** (eigene Abrufe, keine weitere Integration nötig): **Open-Meteo** mit den DWD-ICON-Modellen (Einstrahlung auf die Modulfläche, ohne Konto), **Forecast.Solar** Public (ohne Konto, heute und morgen), **Solcast** Hobbyist (optional, kostenloses Konto: API-Schlüssel und Dachflächen-ID, höchstens 8 Abrufe am Tag). Die **Satelliten-Einstrahlung** von Open-Meteo dient als gemessene Referenz.
- **Wetterfehler je Quelle**: Jede Prognose wird mit ihrer Vorlaufzeit archiviert (0–6 h, 6–24 h, 24–48 h) und mit der von der Integration selbst gemessenen PV-Energie verglichen. Fehler zählen relativ zur Klarhimmel-Energie, damit Winter und Sommer gleich wiegen; Halbwertszeit des Gedächtnisses 21 Tage.
- **Metaprognose**: Jede Quelle wird mit ihrem gelernten Faktor korrigiert und dann mit 1 / Fehlervarianz gewichtet – die genaueste Quelle bekommt das größte Gewicht. Ergebnis mit Bandbreite P10 … P90.
- **Gewichtung im Detail**: Gewicht = 1 / σ² – eine Quelle mit halb so großem Fehler zählt viermal so viel. Der Faktor *a* (0,5–1,6) gleicht dauerhaftes Über- oder Unterschätzen aus; Fehler werden je Vorlaufklasse getrennt gelernt, ältere Tage zählen nach 21 Tagen nur noch halb, und eine neue Quelle startet vorsichtig mit 20 % angenommener Streuung. Rechenbeispiel und alle Regeln: [Handbuch 4.5](docs/guide/user-guide.de.md#45-solarprognose), Formeln und Codestellen: [SOLAR_FORECAST.md](custom_components/ampere_modbus/SOLAR_FORECAST.md).

  ![Solarprognose: Signalfluss](docs/images/diagram-solar.de.svg)
- **Anlagenmodell**: Ein Kalman-Filter vergleicht die gemessene PV mit der Satelliten-Einstrahlung (ohne Prognosefehler) und schätzt die **wirksame Spitzenleistung** – Modulleistung × Systemverluste (Wechselrichter, Leitungen, Einfallswinkel) × Satelliten-Abweichung, also nicht die Nennleistung der Module selbst – und nach einem Jahr Daten ihren Trend; eine Verschattungskarte nach Sonnenstand sammelt den Rest. Schnee oder Ausfall (viel zu wenig PV bei guter Sonne) wird verworfen.
- **Übergabe**: Die P50-Reihe geht an die Prognose-Schnittstelle (`pv_kw`, genutzt vom Netzladen); vorausschauendes Laden nutzt das vorsichtige P25. Ein externes `set_forecast` der letzten 6 Stunden hat Vorrang; ohne Quelldaten wird nichts übergeben.
- Karte `ampere-solar-card`: Statusampel je Quelle, frühere Prognose (vom Vortag) gegen die Messung mit der Abweichung im gezeigten Zeitraum, Metaprognose mit Bandbreite, Quellen, Messung, Genauigkeit je Quelle und Vorlauf, gelernte Spitzenleistung. Sensoren *Solarprognose 24 h* und *Wirksame Spitzenleistung* (aufgezeichnet, für den Langzeittrend).
- Datenschutz: Der Standort von Home Assistant geht nur an die drei Anbieter; der Solcast-Schlüssel bleibt in den Optionen.

### Uhrzeit des Wechselrichters
Der Wechselrichter kennt nur Uhrzeiten, deshalb zählt seine Uhr für die Ladefenster. Die Uhrzeit-Karte zeigt Realzeit, hochgerechnete Wechselrichterzeit und Abweichung (Sensor, aufgezeichnet), mit den Knöpfen *Uhrzeit synchronisieren* (braucht *Schreiben erlauben*) und *Uhrzeit abrufen*.

### Batteriezustand
Sensor *Batteriezustand* (OK / Warnung / Störung aus den Fehler- und Warnwörtern des BMS) und die Batterie-Karte: Clusterdaten, Ladezustand und Gesundheit, Stack-Werte, rechnerische Vollzyklen, Stromgrenzen und Verlauf von SOH/Temperatur.

### Registerzugriff
Alle Register des SAJ-H2-Protokolls stehen in [`registers.py`](custom_components/ampere_modbus/registers.py) (Adresse, Typ, Skalierung, Bereich, Stufe):

- **op** – Betriebsregister (Fenster, Grenzen, Betriebsart …): schreibbar mit *Schreiben erlauben*, übersetzte Namen.
- **expert** – nur im Expertenmodus schreibbar.
- **locked** – werden nie geschrieben (Kommunikation, Schutz, Netzanschlussregeln, Firmware, Werksreset).

Jeder Schreibvorgang wird auf den Bereich geprüft, nutzt Lesen-Ändern-Schreiben bei geteilten Registern und wird zurückgelesen; eine Abweichung wird gemeldet.

## Sicherheit und Parallelbetrieb mit KiwiGrid/EKD

- **Schreiben ist standardmäßig aus.** Vor dem Einschalten einer Steuerung das KiwiGrid-/EKD-HEMS abschalten, sonst überschreiben sich beide Systeme. Die Integration erkennt fremde Änderungen und zieht sich zurück.
- **Nur Administratoren schreiben** (Option, Standard an): Register, Netzladen, Solarverschiebung, Reserve und `set_forecast` lehnen Änderungen von Nutzern ohne Admin-Rechte ab; Automationen und Skripte ohne Benutzer bleiben erlaubt. Jeder Schreibvorgang nennt den Nutzer im Log.
- **Keine Schreibstürme**: Nach einem Fehler warten Netzladen, Solarverschiebung und Reserve 5 min, danach doppelt so lange bis 2 h; eine Schutzregel-Verletzung wird erst nach einer Änderung neu versucht. Zusätzlich gilt ein Schreibbudget von höchstens 20 Schreibvorgängen je Register und Stunde und 150 am Tag. Das Zurückstellen (Ladefenster aus, ursprünglicher Modus und Ladeleistung) wird nie durch das Budget blockiert.
- **Neustart und Neuladen**: Stopp, Entladen und Neuladen warten auf einen laufenden Schritt und stellen dann zurück (Bremse, Ladefenster).
- **Antworten der Prognoseanbieter** werden auf Größe und Plausibilität geprüft; eine verspätete Modbus-Antwort wird nicht als Antwort auf die nächste Anfrage genommen.
- Die bewährten Leseblöcke der Hauptwerte haben dieselben Adressen und Längen wie seit Version 1.6; erweiterte Blöcke werden je Zyklus gestaffelt und zeitlich begrenzt, sodass ein paralleles HEMS seinen Modbus-Platz behält.
- Steuerungen stellen beim Beenden von Home Assistant oder Entladen der Integration zurück, was sie geändert haben; Werte, die zwischenzeitlich ein anderes System geändert hat, bleiben unangetastet.
- Für die Ladegrenzen gelten zwei Schutzregeln: Ladegrenze > Entladegrenze netzparallel + 5, und Entladegrenze netzparallel > Inselgrenze + 5.

**Netzwerksicherheit**: Modbus TCP kennt keine Anmeldung – wer Port 502 erreicht, kann lesen und je nach Wechselrichter schreiben. Den Wechselrichter in einem eigenen Netzsegment bzw. VLAN betreiben, Port 502 nie ins Internet freigeben und Zugriffstoken für den REST-Aufruf `set_forecast` nur dem Prognosesystem geben; nicht mehr benötigte Token widerrufen.

## Sprachen und Barrierefreiheit

- Die Integration folgt der Systemsprache von Home Assistant; Karten und Fehlermeldungen folgen der Profilsprache des jeweiligen Betrachters. Unterstützt: Deutsch, Englisch, Niederländisch, vereinfachtes Chinesisch (auch für traditionelles Chinesisch) und Japanisch; alle anderen auf Englisch.
- Technische Namen der Experten- und gesperrten Register und ihre Optionswerte (z. B. Betriebsart „Self-use“) bleiben englisch, damit sie zum SAJ-Protokoll passen; die Registerbeschreibungen sind deutsch.
- Die Karten folgen Apples Human Interface Guidelines und WCAG AA, während der Entwicklung mit einer automatischen Prüfung im hellen und dunklen Theme getestet: Kontrast ≥ 4,5:1, Schrift ≥ 11 px, Tippflächen ≥ 44 px, beschriftete Bedienelemente, sichtbarer Fokus, keine Bewegung bei *Bewegung reduzieren*.

## Aktualisieren

**Von 1.9.0b3 oder älter auf 1.9.0b4+**: Entity-IDs, Recorder-Historie, Langzeitstatistik und gespeicherte Einstellungen bleiben unverändert (geprüft mit [`tests/ha_migration_check.py`](tests/ha_migration_check.py)). Nur angezeigte Namen ändern sich (z. B. „App Mode“ → „Betriebsart“); selbst vergebene Namen haben Vorrang.

**Achtung:** Die Modus-Auswahlen von Netzladen und Solarverschiebung nutzen die Werte `off`, `limit`, `auto` statt „Aus“, „Preisgrenze“, „Automatisch“. Automationen, Skripte und Templates, die die alten Texte setzen oder vergleichen, müssen angepasst werden; ein Reparatur-Hinweis (Einstellungen → Reparaturen) nennt die Dateien, die sie noch enthalten. Das Attribut `need_source` der Backup-Reserve meldet `night`/`daily`.

Ältere Versionen: siehe [CHANGELOG.md](CHANGELOG.md).

## Fehlersuche

| Meldung / Symptom | Ursache und Abhilfe |
|---|---|
| „Custom element doesn't exist“ | alter Frontend-Cache: Browser neu laden, in der App den Frontend-Cache zurücksetzen |
| Karte: „Kein …-Sensor gefunden“ | Integration zu alt oder Entität deaktiviert; aktualisieren und Sensor aktivieren |
| „Tibber-Integration nicht gefunden“ | Tibber-Integration installieren; bei mehreren Zuhause *Tibber-Zuhause* setzen |
| „Schreiben ist in den Optionen der Integration deaktiviert“ | unter *Konfigurieren* *Schreiben erlauben* einschalten |
| „Uhr des Wechselrichters weicht … min ab“ | *Uhrzeit synchronisieren* drücken |
| „Ein anderes System hat die Einstellungen überschrieben“ | ein anderes HEMS oder eine App hat die Werte geändert – dort das preisbasierte Laden abschalten |
| „…: geschrieben …, zurückgelesen …“ | der Wechselrichter hat den Wert nicht übernommen (anderes System oder abgelehnter Wert) |
| „Kommunikation pausiert nach Fehlern“ | Netz oder Wechselrichter ausgelastet; die nächste erfolgreiche Abfrage gibt das Schreiben wieder frei |
| Reparatur-Hinweis „alte Modus-Texte“ | in den genannten Dateien „Aus“/„Preisgrenze“/„Automatisch“ durch `off`/`limit`/`auto` ersetzen |
| Tagesbilanz bleibt bei „Lernt“ | braucht den Recorder und mindestens 3 vollständige Tage der Energiezähler; *Tagesbilanz neu anlernen* wertet neu aus |
| Gelernte Werte wirken nach einer Änderung falsch | *Tagesbilanz neu anlernen* bzw. *Solarverschiebung Lernstand zurücksetzen* drücken |
| Vorübergehende Lesefehler im Log | kurze Störungen von Wechselrichter oder Netz; zwischengespeicherte Werte bleiben, andere Blöcke laufen weiter |

Für ausführliche Logs in `configuration.yaml` unter `logger:` `custom_components.ampere_modbus: debug` eintragen.

## Entwicklung

**Aufbau** (`custom_components/ampere_modbus/`)

| Modul | Aufgabe |
|---|---|
| `modbus_tcp.py` | eigener Modbus-TCP-Client (Funktionen 0x03, 0x06, 0x10) |
| `registers.py` | Registertabelle, Leseblöcke, Kodieren/Dekodieren, SOC-Regeln |
| `core_values.py` | Hauptwerte: Leseblöcke, Umrechnung, Status- und Fehlertexte nach SAJ-Protokoll (reine Logik) |
| `hub.py` | DataUpdateCoordinator: Abfrage, gestaffelte Erweiterungsblöcke, alle Schreibvorgänge |
| `gridcharge_plan.py` · `gridcharge.py` | Netzlade-Planer (reine Logik) · Steuerung in HA |
| `soc_forecast.py` | Ladezustandsprognose und Blockauswahl für vorausschauendes Laden (reine Logik) |
| `shift.py` · `shift_ha.py` | Solarverschiebung (reine Logik) · Steuerung in HA |
| `balance.py` · `balance_ha.py` | Tagesbilanz-Modell (reine Logik) · Statistik und Kalender in HA |
| `reserve.py` · `reserve_ha.py` | Backup-Reserve und Vorschau |
| `solar_geo.py` · `solar_sources.py` · `solar_learn.py` · `solar_ha.py` | Sonnenstand, Klarhimmel, PV-Modell · Abrufe und Auswertung der Anbieter · Fehlerstatistik, Kalman-Filter, Metaprognose (reine Logik) · Solarprognose in HA |
| `flows.py` · `activity.py` | Energieflüsse mit Vorzeichen (reine Logik) · Aktivitätsprotokoll und Übersichts-Sensoren |
| `forecast.py` · `forecast_ha.py` | Prognose-Eingang und Aktion `set_forecast` |
| `i18n.py` | Laufzeittexte in fünf Sprachen (Niederländisch aus `tools/lang/nl.json`), sprachneutrale Meldungen |
| `legacy.py` | Update-Prüfung auf alte Modus-Texte (Reparatur-Hinweis) |
| `www/*.js` | die fünf Karten (ohne Fremdcode) |

Reine Logikmodule (`*_plan.py`, `shift.py`, `balance.py`, `reserve.py`, `forecast.py`, `registers.py`, `core_values.py`, `modbus_tcp.py`) importieren nichts aus Home Assistant und werden direkt getestet. Codekommentare in `custom_components/` sind englisch: ein Docstring je Funktion und ein Kommentar je logischem Schritt.

**Tests**
- `python -m unittest discover -s tests` – 122 Unit-Tests mit simuliertem Wechselrichter, ohne Home Assistant.
- `tests/ha_migration_check.py` – alte gegen neue Version auf derselben Konfiguration mit Recorder (braucht eine Home-Assistant-Installation); schlägt bei unerwarteten Änderungen fehl.

**Übersetzungen**: [`tools/build_translations.py`](tools/build_translations.py) (Entitätsnamen, Dialoge, Aktion, Reparatur-Hinweis) oder `i18n.py` (Laufzeittexte) bearbeiten, dann `python3 tools/build_translations.py` ausführen – es schreibt `strings.json` und `translations/*.json`.

**Mitarbeit**: Issues und Pull Requests sind willkommen; Grundsätze und Fahrplan in [dev_strategy.md](dev_strategy.md). Zur Entwicklung genügt Python 3.12+ für die Unit-Tests (keine Pakete); `tests/ha_migration_check.py` braucht eine Home-Assistant-Installation; nach Textänderungen `python3 tools/build_translations.py` ausführen. Bitte die Grundsätze beibehalten: keine Fremdbibliotheken, Schreiben standardmäßig aus, KiwiGrid-verträgliche Abfrage, Tests für reine Logik, Texte in allen Sprachen (weitere Sprachen über `tools/lang/<code>.json`).

## Lizenz und Dank

[MIT-Lizenz](LICENSE); Hinweise zu verwendeten Werken und Datenquellen: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Basiert auf [dboeni/home-assistant-ampere-storage-pro-modbus](https://github.com/dboeni/home-assistant-ampere-storage-pro-modbus); die SOC-Schutzregeln folgen der Community-Dokumentation von [stanus74/home-assistant-saj-h2-modbus](https://github.com/stanus74/home-assistant-saj-h2-modbus).

Dies ist eine Community-Integration, kein offizielles Produkt von Home Assistant, SAJ, Ampere German Electric Innovation oder Energiekonzepte Deutschland (EKD). Schreiben auf einen Wechselrichter kann den Betrieb deiner Anlage verändern – Nutzung auf eigene Verantwortung; Schreiben erst einschalten, wenn die Wirkung klar ist.
