[English](user-guide.en.md) · **Deutsch** · [简体中文](user-guide.zh-Hans.md)

# Benutzerhandbuch MAG-Ampere-Storage-Pro-Connect

Stand: Version 2.4.0b1. Dieses Handbuch beschreibt das Gesamtsystem: was es tut, wie es entscheidet, was jede Einstellung bewirkt und welches Verhalten du erwarten kannst. In Home Assistant öffnet es sich über den **?**-Knopf in jeder Karte.

## Inhalt
1. [Auf einen Blick](#1-auf-einen-blick)
2. [Gesamtsystem](#2-gesamtsystem)
3. [Erste Schritte](#3-erste-schritte)
4. [Konzept und Regeln je Funktion](#4-konzept-und-regeln-je-funktion)
5. [Alle Einstellungen und ihre Wirkung](#5-alle-einstellungen-und-ihre-wirkung)
6. [Lernstand](#6-lernstand)
7. [Karten und Dashboard](#7-karten-und-dashboard)
8. [Sicherheit und Parallelbetrieb](#8-sicherheit-und-parallelbetrieb)
9. [Fehlersuche](#9-fehlersuche)
10. [Ausblick](#10-ausblick)
11. [Begriffe](#11-begriffe)

---

## 1. Auf einen Blick

| Frage | Antwort |
|---|---|
| Was ist das? | Eine lokale Home-Assistant-Integration für Hybrid-Wechselrichter Ampere Storage Pro / SAJ H2 / SAJ HS2 mit Batteriespeicher. Sie spricht direkt per Modbus TCP mit dem Wechselrichter – ohne Cloud und ohne Fremdbibliotheken. |
| Was liest sie? | Alle Register des SAJ-H2-Protokolls: PV, Batterie, Netz, Zähler, Einstellungen (rund 450 Entitäten, die meisten standardmäßig aus). |
| Was entscheidet sie? | **Netzladen** zu günstigen Strompreisen, **Solarverschiebung** in die Mittagsspitze, **Backup-Reserve** für Stromausfälle. |
| Was lernt sie? | Tagesbilanz und Verbrauchsprofil aus der Langzeitstatistik, die Güte jeder Solarprognose-Quelle, die wirksame Spitzenleistung deiner PV-Anlage, den besten Zeitpunkt für die Solarverschiebung. |
| Was schreibt sie? | Nur fünf Dinge, und nur wenn du es erlaubst: Ladefenster 7 (Netzladen), Ladeleistungsgrenze 0x364D (Solarverschiebung), Entladegrenze netzparallel 0x3644 (manuelle Reserve), die Uhrzeit, und Register, die du selbst änderst. |
| Was ist voreingestellt? | **Schreiben ist aus.** Jede Steuerung plant zuerst nur und zeigt, was sie tun würde. |

**Das Wichtigste in drei Sätzen:** Die Integration sammelt Preise, Wetterprognosen und das gemessene Verhalten deines Hauses, lernt daraus und entscheidet, wann der Speicher geladen, gebremst oder geschont wird. Jede Entscheidung steht mit Begründung im Aktivitätsprotokoll und in den Karten. Schreiben musst du ausdrücklich erlauben; ohne Erlaubnis siehst du nur die Planung.

---

## 2. Gesamtsystem

### 2.1 Blockschaltbild

![Blockschaltbild](../images/diagram-blocks.de.svg)

Der **Hub** ist die einzige Stelle, die mit dem Wechselrichter spricht. Er liest zyklisch (Standard alle 15 s) und führt alle Schreibvorgänge mit Bereichsprüfung, Schutzregeln und Rücklesen aus. Die Funktionen (Netzladen, Solarverschiebung, Tagesbilanz, Backup-Reserve, Solarprognose, Aktivitätsprotokoll) lesen seine Daten und geben ihm Schreibaufträge.

### 2.2 Architektur mit Ein- und Ausgangsgrößen

![Architektur](../images/diagram-flow.de.svg)

**Eingangsgrößen**

| Quelle | Größe | Einheit, Takt | genutzt von |
|---|---|---|---|
| Wechselrichter (live) | Ladezustand, PV-, Batterie-, Netz-, Hausleistung, Grenzen, Uhrzeit | %, kW, alle 15 s | allen Funktionen |
| Langzeitstatistik (Recorder) | PV, Hausverbrauch, Batterieladung/-entladung, Bezug, Einspeisung je Stunde | kWh, stündlich | Tagesbilanz, Verbrauchsprofil |
| Abwesenheitskalender (optional) | Termine | – | Tagesbilanz, vorausschauendes Laden |
| Kalender Mehrbedarf (optional) | Termine | – | Tagesbilanz, vorausschauendes Laden |
| Tibber (optional) | Preis je Intervall (Stunde oder Viertelstunde) | ct/kWh, alle 15 min | Netzladen |
| Open-Meteo, Forecast.Solar, Solcast (optional) | Einstrahlung auf die Modulfläche bzw. PV-Leistung, 48 h | W/m², kW, alle 30–105 min | Solarprognose |
| Open-Meteo Satellit | gemessene Einstrahlung | W/m², alle 30 min | Anlagenmodell der Solarprognose |
| Externes Modell (optional) | `pv_kw`, Dunkelflaute-Wahrscheinlichkeit | kW, 0…1, je 15 min | Prognose-Schnittstelle |

**Zwischengrößen**

| Größe | Bedeutung | Erzeugt von | genutzt von |
|---|---|---|---|
| Metaprognose P10 … P90 | PV-Leistung je 15 min mit Bandbreite | Solarprognose | Prognose-Schnittstelle, Karte |
| `pv_kw` (P50) | erwartete PV-Leistung | Prognose-Schnittstelle | Netzladen (24-h-Summe) |
| P25 | vorsichtige PV-Leistung | Solarprognose | vorausschauendes Laden |
| Verbrauchsprofil je Stunde | mittlerer Hausverbrauch und PV je Tagesstunde | Tagesbilanz | vorausschauendes Laden |
| Tagestyp | Überschuss · knapp · Defizit · Dunkelflaute | Tagesbilanz | Solarverschiebung |
| Nachtbedarf | Verbrauch vom PV-Ende bis zum nächsten PV-Beginn | Tagesbilanz | Backup-Reserve |

**Ausgangsgrößen**

| Ausgang | Register | Wer schreibt | Bedingung |
|---|---|---|---|
| Ladefenster 7 (Start, Ende, Wochentag, Leistung), Maske, Betriebsart, Betrieb außerhalb der Fenster | 0x3604, 0x3647, 0x365F und Fenster 7 | Netzladen | *Schreiben erlauben* + Schalter *Netzladen Steuerung* |
| Ladeleistungsgrenze Batterie | 0x364D | Solarverschiebung | *Schreiben erlauben* + Schalter *Solarverschiebung Steuerung* |
| Entladegrenze netzparallel | 0x3644 | Backup-Reserve (manuell) | *Schreiben erlauben* + *Backup-Reserve automatisch* aus |
| Uhrzeit | Zeitregister | Knopf *Uhrzeit synchronisieren* | *Schreiben erlauben* |
| Sensoren, Karten, Aktivitätsprotokoll | – | alle | immer |

---

## 3. Erste Schritte

1. **Installieren** über den Marketplace (früher HACS): benutzerdefiniertes Repository `https://github.com/copperowl-at-dusk/MAG-Ampere-Storage-Pro-Connect` als *Integration*, installieren, Home Assistant neu starten.
2. **Einrichten**: Einstellungen → Geräte & Dienste → *Integration hinzufügen* → MAG-Ampere-Storage-Pro-Connect. IP-Adresse eintragen, Port 502 und Unit-ID 2 passen meist.
3. **Dashboard**: Inhalt von [`dashboards/pv-anlage.yaml`](../../dashboards/pv-anlage.yaml) im Raw-Konfigurationseditor eines leeren Dashboards einfügen. Reiter: Übersicht · Parametrierung · Solarverschiebung · Solarprognose · Wartung.
4. **Beobachten**: Ein paar Tage nur planen lassen. Die Karten zeigen, was passieren würde, und warum.
5. **Einschalten**: Erst das KiwiGrid-/EKD-HEMS abschalten, dann unter *Konfigurieren* → *Verbindung, Anlage und Netzladen* **Schreiben erlauben** setzen und die gewünschte Steuerung einschalten.
6. **Solarprognose** (optional): *Konfigurieren* → *Solarprognose* → einschalten, Neigung und Ausrichtung eintragen, eine Quelle wählen. Solcast später im eigenen Schritt.

---

## 4. Konzept und Regeln je Funktion

### 4.1 Netzladen nach Strompreis

**Ziel:** Strom dann ins Netz kaufen und speichern, wenn er deutlich billiger ist als später.

**Prinzip:**
1. Preise kommen über die Tibber-Aktion `tibber.get_prices` (alle 15 min neu, Plan jede Minute).
2. Jedes Intervall bekommt eine eigene Schwelle „lohnt bis“: **75-%-Quantil der späteren Preise × Wirkungsgrad − Mindestabstand**. Im Modus *Preisgrenze* ist die Schwelle deine feste Grenze (ohne Mindestabstand).
3. Geplant wird nur die Energie, die bis zum **Ziel-Ladezustand** fehlt, in den günstigsten Intervallen unter ihrer Schwelle.
4. Die PV-Prognose senkt das Ziel (nur beim Ziel-Laden): Ziel − PV-24-h-Summe × *PV-Anrechnung* / Kapazität.
5. Mit Steuerung wird der laufende Block in **Ladefenster 7** geschrieben, nur für den heutigen Wochentag. Fenster 1–6 bleiben unberührt. Danach wird alles zurückgestellt.

**Vorausschauend laden** (Schalter *Netzladen vorausschauend*): Statt der Lücke zum Ziel rechnet die Planung den Ladezustand in 15-Minuten-Schritten bis zum Ende der bekannten Preise voraus.
- Verbrauch je Stunde aus dem Profil (14 Tage zu Hause, Abwesenheit getrennt) plus *Verbrauchszuschlag*.
- PV je Viertelstunde aus der vorsichtigen P25 der eigenen Solarprognose, sonst aus der Prognose-Schnittstelle (`pv_kw`), sonst aus dem 7-Tage-PV-Profil.
- Der Speicher entlädt bis zur Entladegrenze netzparallel (0x3644).
- Benachbarte günstige Intervalle werden als Block bewertet. Geladen wird nur, wenn der später vermiedene Netzbezug mehr wert ist als Ladekosten plus Mindestabstand je gekaufter kWh.
- Ohne Profil (weniger als 3 vollständige Tage) gilt wieder das Ziel-Laden.
- Abwesenheit und Mehrbedarf aus den Kalendern gelten je Viertelstunde, nur für die Zeit, die ein Termin abdeckt.

**Reserve füllen** (Schalter *Netzladen Reserve füllen*, Modus *Preisgrenze* oder *Automatisch*):
- Liegt die Reserve (Entladegrenze netzparallel 0x3644) über dem Ladezustand, wird die fehlende Energie aus dem Netz geladen, **unabhängig vom Preis**.
- Ab dem Anheben der Reserve hat die Planung *Netzladen Reserve erreichen in* Stunden Zeit (Standard 12 h). In dieser Zeit nimmt sie die günstigsten bekannten Intervalle.
- Mit *Netzladen Höchstpreis Reserve* (0 = ohne Grenze) lässt sich eine Notbremse setzen.
- Das Reserve-Laden stoppt, sobald die Reserve erreicht ist. Lohnt sich ein Intervall zusätzlich wegen des Preises, lädt es wie gewohnt bis zum Ziel.
- Nach dem Erreichen wird erst wieder nachgeladen, wenn mindestens 3 % fehlen. Beim ersten Start oder nach dem Update gilt die vorhandene Reserve nicht als angehoben; erst ein späteres Anheben startet die Frist.
- Unterhalb der Reserve entlädt der Wechselrichter nicht. Die Energie bleibt für einen Netzausfall im Speicher, bis die Reserve gesenkt wird.

**Halten in Billigphasen** (Schalter *Netzladen Halten in Billigphasen*, nur vorausschauend):
- In günstigen Intervallen kann der Speicher seine Ladung aufheben; das Haus läuft dann über das Netz.
- Gehalten wird nur, wenn die Vorhersage zeigt, dass die Energie später teureren Netzstrom ersetzt (abzüglich Mindestabstand je kWh). Reicht der Speicher ohnehin, wird nicht gehalten.
- Umsetzung: Ladefenster 7 mit 1 % Leistung. Das Fenster endet im Wechselrichter von selbst, auch wenn Home Assistant ausfällt.
- PV-Überschuss in einem Halte-Intervall rechnet die Planung vorsichtig als nicht gespeichert.

**Erwartetes Verhalten:**
- Nachts oder mittags bei Niedrigpreisen erscheint ein Ladeblock; die Karte zeigt Preis, Schwelle und Vorteil.
- Reicht die Batterie laut Vorhersage bis zum Ende der bekannten Preise (nur vorausschauend), plant sie nichts („Speicher reicht“).
- Überschreibt ein anderes System die Werte, schaltet die Steuerung sich ab und meldet das.
- Weicht die Uhr des Wechselrichters mehr als 3 min ab, wird kein Fenster gesetzt.
- Nach dem Anheben der Reserve erscheint ein orangefarbener Ladeblock „Laden für die Reserve“; er endet, sobald die Reserve erreicht ist.
- Beim Halten zeigt die Karte türkisfarbene Intervalle und den Status „Hält“.

### 4.2 Solarverschiebung

**Ziel:** An sonnigen Tagen morgens gebremst laden, damit der Speicher die Mittagsspitze aufnimmt. Die Einspeisespitze sinkt, der Speicher wird trotzdem voll.

**Regeln:**
- Verschoben wird nur bei Tagestyp *Überschuss* (7-Tage-Mittel) und Überschuss ≥ 1,5 × freie Speicherkapazität.
- Geplante Freigabe = Mitte des gelernten PV-Fensters − 90 min + gelernter Versatz. Grenzen: PV-Beginn + 1 h … min(späteste Freigabe, PV-Ende − 3 h).
- Vorzeitige Freigabe, wenn die Einspeisung bis auf 300 W an die Einspeisegrenze herankommt, der Speicher zurückfällt oder Netzladen läuft.
- Lernen: mehr als 3 h vor PV-Ende voll → nächstes Mal 30 min später. Nicht voll → 60 min früher. Grenze ±180 min.

**Erwartetes Verhalten:** Höchstens zwei Schreibvorgänge am Tag (Bremse an, Bremse aus). An trüben Tagen passiert nichts.

### 4.3 Tagesbilanz und Abwesenheit

**Ziel:** Verstehen, wie viel das Haus nachts braucht und wie viel die Sonne übrig lässt.

**Regeln:**
- Tag = Stunden mit PV ≥ 0,05 kWh (keine Sonnenaufgangstabellen nötig).
- Nachtbedarf = Hausverbrauch vom PV-Ende bis zum nächsten PV-Beginn. Solarüberschuss = Einspeisung + Batterieladung in den PV-Stunden ohne Netzladung.
- Tagestyp aus 7-Tage-Mitteln: Überschuss (≥ 1,5 × Nachtbedarf), knapp, Defizit, Dunkelflaute (Überschuss < 20 % des Nachtbedarfs).
- Ein Tag ist *abwesend*, wenn ein Kalendertermin mindestens die Hälfte seiner Nacht abdeckt. Abwesende Tage werden getrennt gelernt.
- **Mehrbedarf** (zweiter Kalender, z. B. Feiern oder ihre Vorbereitung): Ein Termin von mindestens 2 h markiert seinen Tag. Solche Tage bleiben aus den normalen Mitteln und Profilen heraus.
- Wie viel mehr das Haus in diesen Zeiten braucht, lernt die Integration Stunde für Stunde gegen das normale Profil. Bis genug Daten da sind, gilt der Startwert 1,3 (30 % mehr); erlaubt sind 0,8 bis 4.
- Die Vorhersage für das vorausschauende Laden rechnet in den Terminzeiten mit diesem Faktor.

**Erwartetes Verhalten:** Vergangene Wochen stehen sofort zur Verfügung, weil die Langzeitstatistik ausgewertet wird. Der Tagestyp erscheint nach 3 vollständigen Tagen.

### 4.4 Backup-Reserve

**Ziel:** Genug Energie für einen Stromausfall zurückhalten.

**Prinzip:** Reserve (kWh) = (Entladegrenze netzparallel 0x3644 − Inselgrenze 0x3645) × Kapazität. Unterhalb der Entladegrenze netzparallel entlädt der Speicher im Netzbetrieb nicht weiter; der Rest steht bei Stromausfall bereit.

**Automatisch (Vorschau):** Erreicht die Dunkelflaute-Wahrscheinlichkeit die *Dunkelflaute-Schwelle*, zeigt die Karte die Reserve für 12 h des gelernten Nachtverbrauchs × 1,2. Es wird noch nichts geschrieben.

**Von Hand:** Schalter *Backup-Reserve automatisch* aus, Regler *Backup-Reserve manuell* setzen (5–95 %, die Karte zeigt die kWh). Die Integration schreibt 0x3644 und prüft die Schutzregeln (Wert > Inselgrenze + 5 und < Ladegrenze − 5). Ändert ein anderes System den Wert, schreibt sie nach 10 min neu, bei weiteren Änderungen in doppelt so langen Abständen bis 6 h.

**Erwartetes Verhalten:** Zurück auf *automatisch* bleibt der zuletzt geschriebene Wert im Wechselrichter stehen. Ohne *Schreiben erlauben* zeigt die Karte „Schreiben ist ausgeschaltet“.

**Rückmeldung des Wechselrichters** (Netzladen-Karte, unter der Reserve): Netzbetrieb oder Inselbetrieb (Stromausfall, aus dem Betriebszustand 0x4004, alle 15 s), die aktive Betriebsart (0x4022, mit Hinweis, wenn sie von der eingestellten 0x3647 abweicht), ein Balken mit Ladezustand, Inselgrenze und Reserve sowie die bei Stromausfall verfügbare Energie ((Ladezustand − Inselgrenze) × Kapazität). Darunter Soll und Ist von 0x3644, 0x3645, 0x3646 und 0x3651 (alle 5 min gelesen, nach jedem Schreiben sofort zurückgelesen): ✓ mit Uhrzeit = geschrieben und bestätigt, ✗ = der Wechselrichter meldet einen anderen Wert (mit Grund), „gelesen“ = ohne Sollvorgabe. Dazu der Binärsensor *Backup-Reserve nicht bestätigt* (Problem, solange Soll ≠ Ist), der Sensor *Verfügbare Notstromenergie* und Ereignisse im Aktivitätsprotokoll (Inselbetrieb begonnen und beendet mit Dauer, Reserve geschrieben, Reserve abweichend); die Übersichtskarte hinterlegt den Inselbetrieb im Diagramm.

### 4.5 Solarprognose

**Ziel:** Die bestmögliche PV-Prognose für 48 h in 15-Minuten-Schritten, die sich selbst an Winter, Sommer und deine Anlage anpasst.

**Prinzip:**
1. **Quellen** (eigene Abrufe): Open-Meteo DWD ICON (Einstrahlung auf die Modulfläche), Forecast.Solar Public (heute und morgen), Solcast Hobbyist (optional, höchstens 8 Abrufe am Tag). Die Satelliten-Einstrahlung dient als gemessene Referenz.
2. **Fehler je Quelle:** Jede Prognose wird mit ihrer Vorlaufzeit (0–6 h, 6–24 h, 24–48 h) archiviert und mit der gemessenen PV verglichen. Fehler zählen relativ zur Klarhimmel-Energie, damit Winter und Sommer gleich wiegen. Gedächtnis: Halbwertszeit 21 Tage.
3. **Metaprognose:** Jede Quelle wird mit ihrem gelernten Faktor korrigiert und mit 1 / Fehlervarianz gewichtet. Die genaueste Quelle bekommt das größte Gewicht. Ergebnis: P10 … P90.
4. **Anlagenmodell:** Ein Kalman-Filter vergleicht gemessene PV mit der Satelliten-Einstrahlung und schätzt die **wirksame Spitzenleistung** (Modulleistung × Systemverluste). Nach einem Jahr kommt der Trend (Alterung) dazu. Eine Verschattungskarte nach Sonnenstand sammelt den Rest. Schnee oder Ausfall werden verworfen.
5. **Übergabe:** P50 an die Prognose-Schnittstelle, P25 an das vorausschauende Laden. Ein externes `set_forecast` der letzten 6 h wird an der Prognose-Schnittstelle nicht überschrieben; das vorausschauende Laden nutzt trotzdem die eigene P25.

**Statusampel je Quelle:** grün = aktuell · gelb = nicht aktuell, wird weiter genutzt · rot = nicht abrufbar, wird nicht genutzt · grau = aus. Nur grüne und gelbe Quellen fließen ein.

**Erwartetes Verhalten:** Nach der ersten eingerichteten Quelle arbeitet die Prognose. In den ersten Tagen sind alle Gewichte ähnlich; mit der Zeit setzt sich die genaueste Quelle durch. Die Karte zeigt gestrichelt die Tagesprognose (6–24 h Vorlauf) über der gemessenen PV und die Abweichung.

### 4.6 Aktivitätsprotokoll und Übersicht

Jede Entscheidung landet mit Begründung im Aktivitätsprotokoll (7 Tage, übersteht Neustarts): Netzladen gestartet, angepasst, beendet; Tagesentscheidung, Bremse und Freigabe der Solarverschiebung; Lernschritte; Übernahme durch ein anderes System; Probleme. Die Übersichtskarte zeigt dazu PV, Haus, Batterie und Netz über 12/24/48 h mit hinterlegten Lade- und Bremsphasen.

### 4.7 Uhrzeit und Batteriezustand

- **Uhrzeit:** Der Wechselrichter kennt nur Uhrzeiten; seine Uhr zählt für die Ladefenster. Die Uhrzeit-Karte zeigt die Abweichung und bietet *Uhrzeit synchronisieren*.
- **Batteriezustand:** OK / Warnung / Störung aus den Fehlerwörtern des BMS, dazu Ladezustand, Gesundheit (SOH), Temperatur und rechnerische Vollzyklen.

### 4.8 Prognose-Schnittstelle für eigene Modelle

Ein äußerer Regelkreis kann PV-Prognose und Dunkelflaute-Wahrscheinlichkeit liefern (15-Minuten-Reihen, bis 2 Tage, 36 h gültig):

```yaml
action: ampere_modbus.set_forecast
data:
  start: "2026-12-28T00:00:00+01:00"
  step_minutes: 15
  pv_kw: [0, 0, 0.3, 1.2]
  dunkelflaute: [0.2, 0.2, 0.4, 0.7]
  source: "mein Modell"
```

**Vorrang der PV-Prognose:** Für die 24-h-Summe (Ziel-Laden): externes `set_forecast` (jünger als 6 h) → eigene Solarprognose (P50) → Feld *PV-Prognose-Sensor* → ohne PV. Beim vorausschauenden Laden: eigene P25 → Prognose-Schnittstelle → 7-Tage-PV-Profil.

---

## 5. Alle Einstellungen und ihre Wirkung

### 5.1 Optionen der Integration (Konfigurieren)

Die Optionen öffnen sich als Menü mit drei Teilen; jeder wird für sich gespeichert.

**Verbindung, Anlage und Netzladen**

| Einstellung | Wirkung | Standard |
|---|---|---|
| Name | Gerätename und Präfix der Entitätsnamen | Ampere.StoragePro |
| IP-Adresse, Modbus-TCP-Port, Unit-ID | Verbindung zum Wechselrichter | –, 502, 2 |
| Abfrageintervall | Sekunden zwischen zwei Abfragen; kürzer = schneller, aber mehr Last | 15 s |
| Batterie-Nennkapazität | genutzt, wenn der Wechselrichter keine Kapazität meldet | 16 kWh |
| Wechselrichter-Nennleistung | Umrechnung der Prozent-Leistungsgrenzen in kW | 6 kW |
| PV-Nennleistung | Bezug der Einspeisegrenze der Solarverschiebung und Startwert der Solarprognose | 8 kW |
| Alle Register lesen | erweiterte Registertabelle, gestaffelt und KiwiGrid-verträglich | ein |
| **Schreiben erlauben** | Betriebsregister dürfen geschrieben werden; ohne dies plant alles nur | **aus** |
| Expertenmodus | zusätzlich Expertenregister schreibbar | aus |
| **Schreiben nur durch Administratoren** | Nutzer ohne Admin-Rechte können alles sehen, aber nichts ändern, was in den Wechselrichter schreibt; Automationen sind nicht betroffen | **an** |
| Tibber-Zuhause | Spitzname des Zuhauses (leer = erstes) | – |
| PV-Prognose-Sensor | Ersatz für die 24-h-PV-Summe, wenn keine Zeitreihe da ist | – |
| Abwesenheitskalender | Termine markieren Abwesenheit | – |
| Kalender Mehrbedarf | Termine markieren Zeiten mit mehr Verbrauch (Feiern, Vorbereitung) | – |
| PV-Einspeisegrenze, Grundlast, flexible Last, max. Speicher-Ladeleistung, Sicherheitsreserve Abregelung | gespeichert, noch ohne Wirkung (für spätere Steuerfunktionen) | – |

**Solarprognose**

| Einstellung | Wirkung | Standard |
|---|---|---|
| Eigene Solarprognose an | startet Abrufe, Lernen und Übergabe | an (im Schritt vorgeschlagen) |
| Modulneigung | 0 = flach, 90 = senkrecht | 35° |
| Modulausrichtung | 0 = Süd, −90 = Ost, 90 = West | 0° |
| Open-Meteo, Forecast.Solar | Quellen ohne Konto | beide an |
| Prognose im Feld *PV-Prognose-Sensor* eintragen | trägt den eigenen Sensor als Ersatzwert ein | an, wenn das Feld leer ist |

Eine Änderung von Neigung, Ausrichtung oder PV-Nennleistung setzt das Gelernte der Solarprognose zurück; Solcast bleibt erhalten.

**Solcast hinzufügen:** Kostenloses Hobbyist-Konto anlegen, Dachfläche im Solcast-Toolkit eintragen, API-Schlüssel einfügen. Der Schlüssel wird sofort geprüft, danach wählst du die Dachfläche. Leerer Schlüssel entfernt Solcast.

### 5.2 Entitäten zum Bedienen

**Netzladen**

| Entität | Wirkung | Bereich, Standard |
|---|---|---|
| Netzladen Modus | Aus · Preisgrenze · Automatisch | Aus |
| Netzladen Steuerung | schreibt den Plan in Ladefenster 7 | aus |
| Netzladen vorausschauend | Ladezustand vorausrechnen statt Lücke zum Ziel füllen | aus |
| Netzladen Preisgrenze | Schwelle im Modus *Preisgrenze* | −20 … 100 ct/kWh, 22 |
| Netzladen Ziel-Ladezustand | Obergrenze der Netzladung | 10 … 100 %, 80 |
| Netzladen Ladeleistung | Leistung im Ladefenster | 0,5 … 20 kW, 3 |
| Netzladen Mindestabstand | Vorteil, den ein Intervall mindestens bringen muss | 0 … 30 ct/kWh, 5 |
| Netzladen Wirkungsgrad | Verluste beim Laden und Entladen | 60 … 100 %, 90 |
| Netzladen PV-Anrechnung | Anteil der PV-Prognose, der das Ziel senkt | 0 … 100 %, 50 |
| Netzladen Preiszuschlag | fester Aufschlag auf jeden Tibber-Preis | −20 … 40 ct/kWh, 0 |
| Netzladen Verbrauchszuschlag | Sicherheitszuschlag auf den gelernten Verbrauch | 0 … 50 %, 10 |
| Netzladen Reserve füllen | lädt eine angehobene Reserve aus dem Netz, unabhängig vom Preis | an |
| Netzladen Reserve erreichen in | Zeit ab dem Anheben der Reserve | 1 … 48 h, 12 |
| Netzladen Höchstpreis Reserve | kein Reserve-Laden über diesem Preis (0 = ohne Grenze) | 0 … 100 ct/kWh, 0 |
| Netzladen Halten in Billigphasen | hält die Ladung in günstigen Intervallen, wenn es sich lohnt (nur vorausschauend) | an |

**Solarverschiebung**

| Entität | Wirkung | Bereich, Standard |
|---|---|---|
| Solarverschiebung Modus | Aus · Automatisch | Aus |
| Solarverschiebung Steuerung | schreibt die Bremse in 0x364D | aus |
| Solarverschiebung Bremsleistung | Ladeleistung während der Bremse | 0,2 … 6 kW, 1 |
| Solarverschiebung späteste Freigabe | Uhrzeit, ab der nie mehr gebremst wird | 11 … 16 h, 14 |
| Solarverschiebung Einspeisegrenze | Freigabe, wenn die Einspeisung diesen Anteil der PV-Nennleistung erreicht | 30 … 100 %, 60 |
| Solarverschiebung Lernstand zurücksetzen | löscht Versatz und Verlauf | Knopf |

**Backup-Reserve und Tagesbilanz**

| Entität | Wirkung | Bereich, Standard |
|---|---|---|
| Backup-Reserve automatisch | an = berechnete Vorschau, aus = Wert von Hand wird geschrieben | an |
| Backup-Reserve manuell | Entladegrenze netzparallel in % | 5 … 95 % |
| Dunkelflaute-Schwelle | ab dieser Wahrscheinlichkeit erhöht die Vorschau die Reserve | 0 … 100 %, 50 |
| Tagesbilanz neu anlernen | alle gelernten Tage verwerfen und neu auswerten | Knopf |
| Uhrzeit synchronisieren · Uhrzeit abrufen | Uhr des Wechselrichters stellen bzw. lesen | Knöpfe |

**Wichtige Sensoren:** Netzladen Plan · Solarverschiebung · Tagesbilanz · Nachtbedarf · Backup-Reserve · Verfügbare Notstromenergie · Backup-Reserve nicht bestätigt · PV-Prognose 24 h · Dunkelflaute-Wahrscheinlichkeit · Solarprognose 24 h · Wirksame Spitzenleistung · Aktivitätsprotokoll · Batteriezustand · Uhrzeitabweichung Wechselrichter · vier Fluss-Sensoren (PV, Batterie, Netz, Haus).

### 5.3 Register und Schutzregeln

- **op** – Betriebsregister (Fenster, Grenzen, Betriebsart): schreibbar mit *Schreiben erlauben*.
- **expert** – nur im Expertenmodus.
- **locked** – werden nie geschrieben (Kommunikation, Schutz, Netzanschlussregeln, Firmware).
- Schutzregeln: Ladegrenze 0x3646 > Entladegrenze netzparallel 0x3644 + 5 und 0x3644 > Inselgrenze 0x3645 + 5.
- Jeder Schreibvorgang wird auf den Bereich geprüft, nutzt Lesen-Ändern-Schreiben bei geteilten Registern und wird zurückgelesen.
- Schnelle Änderungen desselben Werts (z. B. ein Regler, der zweimal kurz hintereinander verstellt wird) gehen nicht verloren: Läuft gerade ein Schreibvorgang, wird danach nur der neueste Wert geschrieben. Solange ein Wert geschrieben wird, gilt er nicht als „von einem anderen System geändert“.

---

## 6. Lernstand

Jede lernende Komponente zeigt in ihrer Karte einen Balken mit Prozent und Menge. 100 % heißt: Die Komponente hat die Datenmenge, für die sie gebaut ist; sie lernt danach weiter.

| Lernteil | Karte | voll bei | ab wann nutzbar |
|---|---|---|---|
| Tagestyp | Tagesbilanz | 7 Tage | 3 Tage |
| Verbrauchsprofil je Stunde | Tagesbilanz, Netzladen | 14 Tage zu Hause | 3 Tage |
| PV-Profil je Stunde | Tagesbilanz, Netzladen | 7 Tage | 3 Tage |
| Tagesverbrauch (Reserve, Ersatz ohne Nachtbedarf; Mittel der letzten 7 Tage) | Netzladen | 14 Tage | 1 Tag (vorher Monatsmittel) |
| Freigabezeit | Solarverschiebung | 14 Tage | sofort (Versatz 0) |
| Fehler und Faktor je Quelle | Solarprognose | 300 Werte je Vorlaufklasse | sofort (Startwerte) |
| Wirksame Spitzenleistung | Solarprognose | 200 Werte | sofort (Nennleistung) |
| Verschattungskarte | Solarprognose | alle Sonnenpositionen des Jahres (bei 51° N rund 160) | je Position ab 5 Werten |
| Alterung (Drift) | Solarprognose | 365 Tage | nach einem Jahr |
| Mehrbedarf (Kalender) | Tagesbilanz, Netzladen | 24 Stunden in Mehrbedarfs-Terminen | sofort (Startwert 1,3) |

Ein Wert entspricht einer Viertelstunde mit Tageslicht; im Winter kommen etwa 25–35 am Tag zusammen, im Sommer mehr. Bei der Spitzenleistung zählen nur Viertelstunden mit ≥ 150 W/m² Einstrahlung, im Winter deutlich weniger.

---

## 7. Karten und Dashboard

| Karte | Inhalt |
|---|---|
| `ampere-overview-card` | was der Speicher jetzt tut und warum, Leistungen über die Zeit, Summen, Ereignisse |
| `ampere-grid-charge-card` | Preise, Schwellen, Plan, Ladezustandsprognose, Backup-Reserve mit Schalter, Lernstand |
| `ampere-shift-card` | Tagesentscheidung, Bremse, Freigabe, Verlauf, Lernstand |
| `ampere-solar-card` | Metaprognose, Quellen mit Ampel, Prognose gegen Messung, Genauigkeit, Anlage, Lernstand |
| `ampere-balance-card` | Tagesbilanzen, Nachtbedarf, Überschuss, Tagestyp, Lernstand |
| `ampere-battery-card` | Batteriezustand, SOH, Temperatur, Zyklen |
| `ampere-clock-card` | Uhrzeit und Abweichung des Wechselrichters |

Jede Karte findet ihren Sensor selbst und folgt der Sprache deines Profils. Der **?**-Knopf oben rechts öffnet dieses Handbuch an der passenden Stelle.

---

## 8. Sicherheit und Parallelbetrieb

- **Schreiben ist standardmäßig aus.** Vor dem Einschalten einer Steuerung das KiwiGrid-/EKD-HEMS abschalten, sonst überschreiben sich beide Systeme.
- **Nur Administratoren schreiben** (Option, Standard an): Register, Netzladen, Solarverschiebung, Reserve und `set_forecast` lehnen Änderungen von Nutzern ohne Admin-Rechte ab; Automationen und Skripte ohne Benutzer bleiben erlaubt. Jeder Schreibvorgang nennt den Nutzer im Log.
- **Keine Schreibstürme**: Nach einem Fehler warten Netzladen, Solarverschiebung und Reserve 5 min, danach doppelt so lange bis 2 h; eine Schutzregel-Verletzung wird erst nach einer Änderung neu versucht. Zusätzlich gilt ein Schreibbudget von höchstens 20 Schreibvorgängen je Register und Stunde und 150 am Tag. Das Zurückstellen (Ladefenster aus, ursprünglicher Modus und Ladeleistung) wird nie durch das Budget blockiert.
- **Neustart und Neuladen**: Stopp, Entladen und Neuladen warten auf einen laufenden Schritt und stellen dann zurück (Bremse, Ladefenster).
- **Antworten der Prognoseanbieter** werden auf Größe und Plausibilität geprüft; eine verspätete Modbus-Antwort wird nicht als Antwort auf die nächste Anfrage genommen.
- Die Integration erkennt fremde Änderungen beim Netzladen und schaltet die Steuerung ab; die manuelle Reserve schreibt höchstens alle 10 min neu. Die Solarverschiebung prüft 0x364D nur vor dem Bremsen (ist der Wert schon niedriger, bremst sie an dem Tag nicht).
- Beim Beenden von Home Assistant stellen Netzladen und Solarverschiebung zurück, was sie geändert haben; die manuelle Reserve behält ihren Wert absichtlich.
- **Netzwerk:** Modbus TCP kennt keine Anmeldung. Den Wechselrichter in ein eigenes Netzsegment stellen, Port 502 nie ins Internet freigeben.
- **Datenschutz:** Der Standort von Home Assistant geht nur an die Prognoseanbieter; der Solcast-Schlüssel bleibt in den Optionen.

---

## 9. Fehlersuche

| Symptom | Ursache und Abhilfe |
|---|---|
| Karte: „Custom element doesn't exist“ | alter Frontend-Cache: Browser neu laden, in der App den Cache zurücksetzen |
| Karte: „Kein …-Sensor gefunden“ | Entität deaktiviert oder Funktion aus; aktivieren |
| „Schreiben ist in den Optionen der Integration deaktiviert“ | *Konfigurieren* → *Schreiben erlauben* |
| „Uhr des Wechselrichters weicht … ab“ | *Uhrzeit synchronisieren* |
| „Ein anderes System hat die Einstellungen überschrieben“ | anderes HEMS oder App abschalten |
| Solarprognose-Quelle rot | Anbieter nicht erreichbar oder Schlüssel falsch; Fehlertext steht hinter der Quelle |
| Solarprognose zeigt nichts | Prognose in den Optionen einschalten und eine Quelle wählen |
| Tagesbilanz bleibt bei „Lernt“ | braucht den Recorder und 3 vollständige Tage |
| Backup-Reserve nicht geschrieben | Schutzregel verletzt (Meldung nennt die Grenzen) oder Schreiben aus |

Ausführliche Logs: in `configuration.yaml` unter `logger:` `custom_components.ampere_modbus: debug`.

---

## 10. Ausblick

Geplant (siehe [dev_strategy.md](../../dev_strategy.md)):
- Automatische Backup-Reserve, die 0x3644 aus Dunkelflaute und Nachtbedarf selbst setzt.
- Restfehler-Analyse der Solarprognose mit Hinweisen auf systematische Fehler; ein neuronales Netz nach etwa 60 Tagen Daten (mit eigenem Lernstand).
- Eigene Börsenpreis-Prognose über die bekannten Tibber-Preise hinaus (bis etwa +48 h) aus Wind-, Solar- und Lastprognosen. So erkennt die Planung drohende teure Stunden früher.
- Steuerbare Verbrauchseinrichtungen nach § 14a EnWG und Abrechnung gemischter Speicher (MiSpeL) als Ablösung des EKD-HEMS.

---

## 11. Begriffe

| Begriff | Bedeutung |
|---|---|
| SOC | Ladezustand der Batterie in % |
| Entladegrenze netzparallel | Ladezustand, bis zu dem der Speicher im Netzbetrieb entlädt (0x3644) |
| Inselgrenze | Ladezustand, bis zu dem der Speicher bei Stromausfall entlädt (0x3645) |
| P10 / P25 / P50 / P90 | Prognosewerte, die mit 10 / 25 / 50 / 90 % Wahrscheinlichkeit nicht überschritten werden |
| Klarhimmel-Energie | PV-Energie bei wolkenlosem Himmel; Maßstab für Fehler |
| Dunkelflaute | Zeit mit wenig Sonne und Wind |
| Vorlaufklasse | Abstand zwischen Prognose und Zielzeit: 0–6 h, 6–24 h, 24–48 h |
