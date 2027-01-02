[English](user-guide.en.md) · **Deutsch** · [简体中文](user-guide.zh-Hans.md) · [Nederlands](user-guide.nl.md)

# Benutzerhandbuch SAJ H2 Storage HEMS

Stand: Version 3.16.0. Dieses Handbuch beschreibt das Gesamtsystem: was es tut, wie es entscheidet, was jede Einstellung bewirkt und welches Verhalten du erwarten kannst. In Home Assistant öffnet es sich über den **?**-Knopf in jeder Karte.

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
12. [Anhang A – Feldtests (offene Tests)](#12-anhang-a--feldtests-offene-tests)
13. [Anhang B – Variablen im Protokoll](#13-anhang-b--variablen-im-protokoll)
14. [Anhang C – Künstliche Intelligenz und EU AI Act](#14-anhang-c--künstliche-intelligenz-und-eu-ai-act)

---

## 1. Auf einen Blick

| Frage | Antwort |
|---|---|
| Was ist das? | Eine lokale Home-Assistant-Integration für SAJ-Hybrid-Wechselrichter H2 mit SAJ-Hochvoltakku B2 und das SAJ-All-in-One-System HS2. Sie funktioniert auch mit dem Speicher Ampere.StoragePro (Ampere Storage Pro) in der Ausführung mit SAJ-Wechselrichter; verkauft hat ihn Energiekonzepte Deutschland (EKD), die nach Eröffnung des Insolvenzverfahrens am 1. Dezember 2026 den Geschäftsbetrieb eingestellt hat. Der ältere Ampere.Storage (SolarMax) passt nicht. Sie spricht direkt per Modbus TCP mit dem Wechselrichter – ohne Cloud und ohne Fremdbibliotheken. |
| Was liest sie? | Alle Register des SAJ-H2-Protokolls: PV, Batterie, Netz, Zähler, Einstellungen (rund 450 Entitäten, die meisten standardmäßig aus). |
| Was entscheidet sie? | **Netzladen** zu günstigen Strompreisen, **Reserve füllen** nach dem Anheben der Reserve, **Halten** der Ladung in Billigphasen, **Solarverschiebung** in die Mittagsspitze, **Backup-Reserve** für Stromausfälle. |
| Was lernt sie? | Tagesbilanz und Verbrauchsprofil aus der Langzeitstatistik, den Mehrbedarf bei Feiern und ihrer Vorbereitung aus dem Kalender, die Güte jeder Solarprognose-Quelle, die wirksame Spitzenleistung deiner PV-Anlage, den besten Zeitpunkt für die Solarverschiebung. |
| Was schreibt sie? | Nur fünf Dinge, und nur wenn du es erlaubst: Ladefenster 7 (Netzladen, Reserve füllen und Halten), Ladeleistungsgrenze 0x364D (Solarverschiebung), Entladegrenze netzparallel 0x3644 (manuelle Reserve), die Uhrzeit, und Register, die du selbst änderst. |
| Was ist voreingestellt? | **Schreiben ist aus.** Jede Steuerung plant zuerst nur und zeigt, was sie tun würde. |

**Das Wichtigste in drei Sätzen:** Die Integration sammelt Preise, Wetterprognosen und das gemessene Verhalten deines Hauses, lernt daraus und entscheidet, wann der Speicher geladen, gebremst oder geschont wird. Jede Entscheidung steht mit Begründung im Aktivitätsprotokoll und in den Karten. Schreiben musst du ausdrücklich erlauben; ohne Erlaubnis siehst du nur die Planung.

---

## 2. Gesamtsystem

![Schaubild: Haus mit PV-Anlage, Speicher und Home Assistant](../images/system-house.de.svg)

So hängt alles zusammen: Die PV-Anlage auf dem Dach liefert Gleichstrom (DC) an den Wechselrichter im Keller. Er lädt und entlädt den Batteriespeicher und versorgt über Zähler und Hausanschluss das Haus; Überschuss geht ins Stromnetz. Home Assistant läuft auf einem Raspberry Pi und spricht über das Heimnetz (LAN) per Modbus TCP mit dem Wechselrichter; Preise und Wetterprognosen kommen über das Internet.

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
| Kalender Mehrbedarfe (optional) | Termine | – | Tagesbilanz, vorausschauendes Laden |
| Tibber (optional) | Preis je Intervall (Stunde oder Viertelstunde) | ct/kWh, alle 15 min | Netzladen |
| Open-Meteo, Forecast.Solar, Solcast (optional) | Einstrahlung auf die Modulfläche bzw. PV-Leistung, 48 h | W/m², kW, alle 30–105 min | Solarprognose |
| Open-Meteo Satellit | gemessene Einstrahlung | W/m², alle 30 min | Anlagenmodell der Solarprognose |
| Externes Modell (optional) | `pv_kw`, Dunkelflaute-Wahrscheinlichkeit | kW, 0…1, je 15 min | Prognose-Schnittstelle |

**Zwischengrößen**

| Größe | Bedeutung | Erzeugt von | genutzt von | Im Protokoll |
|---|---|---|---|---|
| Metaprognose P10 … P90 | PV-Leistung je 15 min mit Bandbreite | Solarprognose | Prognose-Schnittstelle, Karte | – |
| `pv_kw` (P50) | erwartete PV-Leistung | Prognose-Schnittstelle | Netzladen (24-h-Summe) | [`pv_kwh`](#v-pv_kwh) |
| P25 | vorsichtige PV-Leistung | Solarprognose | vorausschauendes Laden | – |
| Verbrauchsprofil je Stunde | mittlerer Hausverbrauch und PV je Tagesstunde | Tagesbilanz | vorausschauendes Laden | – |
| Tagestyp | Überschuss · knapp · Defizit · Dunkelflaute | Tagesbilanz | Solarverschiebung | [`day_type`](#v-day_type) |
| Nachtbedarf | Verbrauch vom PV-Ende bis zum nächsten PV-Beginn | Tagesbilanz | Backup-Reserve | – |
| Mehrbedarfsfaktor | wie viel mehr das Haus in Mehrbedarfs-Terminen braucht | Tagesbilanz | vorausschauendes Laden | – |
| Frist der Reserve | Zeitpunkt, bis zu dem eine angehobene Reserve erreicht sein soll | Netzladen | Netzladen | – |

**Ausgangsgrößen**

| Ausgang | Register | Wer schreibt | Bedingung | Im Protokoll |
|---|---|---|---|---|
| Ladefenster 7 (Start, Ende, Wochentag, Leistung), Maske, Betriebsart, Betrieb außerhalb der Fenster | 0x3604, 0x3647, 0x365F und Fenster 7 | Netzladen (auch Reserve füllen; Halten mit 1 % Leistung) | *Schreiben erlauben* + Schalter *Netzladen Steuerung* | [`start`](#v-start), [`end`](#v-end), [`pct`](#v-pct), [`window`](#v-window) |
| Ladeleistungsgrenze Batterie | 0x364D | Solarverschiebung | *Schreiben erlauben* + Schalter *Solarverschiebung Steuerung* | [`pct`](#v-pct), [`saved_pct`](#v-saved_pct) |
| Entladegrenze netzparallel | 0x3644 | Backup-Reserve (manuell) | *Schreiben erlauben* + *Backup-Reserve automatisch* aus | [`target`](#v-target), [`actual`](#v-actual) |
| Uhrzeit | Zeitregister | Knopf *Uhrzeit synchronisieren* | *Schreiben erlauben* | – |
| Sensoren, Karten, Aktivitätsprotokoll | – | alle | immer | – |

---

## 3. Erste Schritte

1. **Installieren** über den Marketplace (früher HACS): benutzerdefiniertes Repository `https://github.com/copperowl-at-dusk/SAJH2StorageHEMS` als *Integration*, installieren, Home Assistant neu starten.
2. **Einrichten**: Einstellungen → Geräte & Dienste → *Integration hinzufügen* → SAJ H2 Storage HEMS. IP-Adresse eintragen, Port 502 und Unit-ID 2 passen meist.
3. **Dashboard**: Kommt von selbst. Nach dem Einrichten steht in der Seitenleiste **PV-Anlage** (Adresse `/saj-pv`; die frühere Adresse `/ampere-pv` und die alten Kartentypen `custom:ampere-…` funktionieren weiter) mit den Reitern Übersicht · Parametrierung · Solarverschiebung · Solarprognose · Wartung, vorn die Gesamtsystem-Karte. Abschalten oder nur für Administratoren: siehe [Kapitel 7](#7-karten-und-dashboard). Von Hand geht es weiterhin mit [`dashboards/pv-anlage.yaml`](../../dashboards/pv-anlage.yaml) im Raw-Konfigurationseditor eines leeren Dashboards.
4. **Beobachten**: Ein paar Tage nur planen lassen. Die Karten zeigen, was passieren würde, und warum.
5. **Kalender** (optional): In Home Assistant zwei lokale Kalender anlegen, z. B. „Abwesenheit“ und „Mehrbedarf“, und unter *Konfigurieren* verknüpfen.
6. **Einschalten**: Erst das KiwiGrid-/EKD-HEMS abschalten, dann unter *Konfigurieren* → *Verbindung, Anlage und Netzladen* **Schreiben erlauben** setzen und die gewünschte Steuerung einschalten.
7. **Solarprognose** (optional): *Konfigurieren* → *Solarprognose* → einschalten, Neigung und Ausrichtung eintragen, eine Quelle wählen. Solcast später im eigenen Schritt.

---

## 4. Konzept und Regeln je Funktion

### 4.1 Netzladen nach Strompreis

**Ziel:** Strom dann ins Netz kaufen und speichern, wenn er deutlich billiger ist als später.

**Prinzip:**
1. Preise kommen über die Tibber-Aktion `tibber.get_prices` (alle 15 min neu, Plan jede Minute).
2. Jedes Intervall bekommt eine eigene Schwelle „lohnt bis“: **75-%-Quantil der späteren Preise × Wirkungsgrad − Mindestabstand**. Im Modus *Preisgrenze* ist die Schwelle deine feste Grenze (ohne Mindestabstand). Zählt die Preisschätzung im Plan, gehören die geschätzten Stunden zu den späteren Preisen: Dann hat jedes bekannte Intervall bis zum Schluss eine Schwelle, und die Karte setzt die orange Linie über den geschätzten Stunden gepunktet fort (nur zur Anzeige – geladen wird weiter nur bei bekanntem Preis). Zählt die Schätzung (noch) nicht im Plan, bleibt die durchgezogene Linie die Schwelle, nach der entschieden wird; sie endet eine Stunde vor dem Ende der bekannten Preise, weil danach keine vier späteren Intervalle mehr folgen. Ab dort setzt sich die Linie gepunktet fort – in der letzten Stunde der bekannten Preise und über den geschätzten Stunden – mit der Schwelle, die mit der Schätzung gälte (*lohnt bis mit Schätzung (zählt nicht im Plan)*); am Übergang verbindet eine senkrechte Stufe beide Teile. Das Band 10–90 % wird oben abgeschnitten, wenn es mehr als 30 % über alle anderen Werte hinausreicht (Legende: „oben abgeschnitten“); die genaue Spanne zeigt das Antippen. Die Legende nennt nur, was im Diagramm zu sehen ist, auch *jetzt* und die angetippte Stunde.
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
- Umsetzung: Ladefenster 7 mit 1 % Leistung. Das Fenster endet im Wechselrichter zur geschriebenen Uhrzeit, auch wenn Home Assistant ausfällt.
- PV-Überschuss in einem Halte-Intervall rechnet die Planung vorsichtig als nicht gespeichert.

**Leistung anpassen** (Schalter *Netzladen Leistung anpassen*, Standard: an): Die *Ladeleistung höchstens* ist die Obergrenze. Die Planung verteilt die Leistung je Intervall:
- Das günstigste Intervall eines Ladeblocks lädt mit voller Leistung (bis zur Obergrenze, z. B. 10 kW).
- Intervalle mit (fast) gleichem Preis (bis 0,5 ct/kWh Unterschied) teilen sich die restliche Energie gleichmäßig, gerundet auf 0,5 kW. Der Block darf dafür in benachbarte Intervalle zum selben Preis wachsen, die sich ebenfalls lohnen.
- Bei gleichem Preis kommen spätere Intervalle zuerst dran: Der Speicher steht so kürzer voll.
- Nie unter 20 % der Nennleistung (bei 10 kW: 2 kW), weil der Wechselrichter darunter schlechter arbeitet.
- Energie wird nur innerhalb eines Blocks verschoben; der Ladezustand am Ende jedes Blocks bleibt wie geplant.
- Warum: Niedrigerer Strom bedeutet weniger Wärme und weniger Verluste. Für die Alterung von LFP-Speichern zählt vor allem, wie lange sie voll und warm stehen; die Ladeleistung spielt bis etwa 0,5 C kaum eine Rolle.
- Der Wechselrichter bekommt ein neues Ladefenster, wenn sich die Leistung ändert; kleine Änderungen (unter 10 Prozentpunkten der Nennleistung) werden nicht geschrieben. Aus = jedes geplante Intervall mit der Obergrenze wie bisher.
- In der Karte zeigt die Zeile *Leistung anpassen* die aktuelle Leistung; beim Tippen ins Preisdiagramm steht die geplante Leistung je Intervall.
- Im Protokoll steht *Ladeleistung geplant* mit jedem Ladeblock: Beginn–Ende · kW · kWh aus dem Netz · mittlerer Preis (Stufe 2; Stufe 3: Variable `power_plan`). Ein neuer Eintrag kommt, wenn sich die Blöcke ändern; ändert sich nur die Leistung, höchstens alle 15 Minuten. *Netzladen gestartet / angepasst* enthält dieselbe Liste.

**Eigene Preisprognose** (Sensor *Preisprognose*, Schalter *Preisprognose aus dem Internet* und *Preisprognose im Plan nutzen*):
- Die Strompreise sind nur bis zum Ende des Folgetags bekannt (die Preise für morgen kommen am frühen Nachmittag). Für die Stunden danach schätzt die Integration die Preise selbst, bis 48 h voraus: ein vorsichtiger Wert (10 %), ein mittlerer und ein hoher (90 %).
- Drei Stufen, die beste verfügbare gilt:
  1. **Wettermodell:** Börsenpreis aus Wind, Sonne, Temperatur, Tagtyp und Stunde (ähnliche Stunden der letzten 90 Tage) sowie „Brückentag oder zwischen den Jahren“ (24.12.–1.1. und Werktage zwischen Feiertag und Wochenende), umgerechnet in deinen Tarifpreis über die gelernte Beziehung Tarif ↔ Börse. Die Beziehung lernt sie aus Stunden, für die Börsenpreis und dein Tarifpreis bekannt sind; dafür holt sie die Börsenpreise von gestern bis morgen alle 3 h. **Niveaukorrektur:** Das Modell schätzt auch die letzten 36 bekannten Stunden; der Median der Abweichung zu deinen echten Preisen (ab 12 Stunden, höchstens ±15 ct) wird auf die Schätzung danach angerechnet. Die Karte zeigt ihn als „Wettermodell, Niveau … ct“. Braucht Internet und mindestens 14 Tage Lerndaten.
  2. **Eigene Preise:** deine Tarifpreise der letzten 28 Tage zur gleichen Stunde und am gleichen Tagtyp (Werktag, Samstag, Sonn-/Feiertag); neuere Tage zählen mehr. Braucht kein Internet.
  3. **Wie heute:** der heutige Preis zur gleichen Stunde.
- **Ohne Internet** (oder Schalter aus) rechnet sie mit Stufe 2 oder 3 weiter. Nach einem Fehler versucht sie es nach 1 h erneut.
- **Im Plan** zählt die Schätzung nur, wenn *Preisprognose im Plan nutzen* an ist (Standard: aus) und die Güte belegt ist: mindestens 14 Tage geprüft und im Mittel genauer als „morgen wie heute“. Geprüft wird auf zwei Wegen: im **laufenden Test** (jede vorab gemachte Schätzung gegen den später bekannten Preis) und im **Nachtest** auf den angelernten Tagen (für jeden der letzten 30 Tage schätzt das Modell nur mit Daten, die mindestens zwei Tage älter sind). Der Nachtest gibt die Schätzung sofort nach dem Anlernen frei, wenn er besser ist; ab 3 Tagen im laufenden Test nimmt ein schlechteres Ergebnis dort die Freigabe zurück. Die Karte zeigt unter dem Schalter den *Gütetest* mit beiden Ergebnissen, das Protokoll die Einträge *Preisprognose: Nachtest* und *Güte geändert*. Dann bewertet die Vorhersage die Stunden nach den bekannten Preisen mit dem vorsichtigen Wert. Geladen wird weiterhin nur in Intervallen mit bekanntem Preis.
- Die Karte zeigt die Schätzung gestrichelt mit dem Band 10–90 %, darunter Quelle, Güte und ob sie im Plan zählt. Tippe ins Preisdiagramm: über dem Diagramm erscheinen die Werte der Stunde (bekannter Preis oder Schätzung mit Spanne). Jede Schätzung hat ein Band von mindestens ±8 % (mindestens 1 ct/kWh). Unter dem Schalter *Preisprognose im Plan nutzen* steht der Lernstand: geprüfte Tage von 14 mit dem voraussichtlichen Datum, der bisherige Fehler im Vergleich zu „wie heute“ und, sobald belegt, „bereit – Einschalten ist jetzt sinnvoll“. Beide Schalter stehen in der Netzladen-Karte unter *Vorausschauend laden* (nur wenn vorausschauendes Laden an ist) und auf der Geräteseite.
- Datenquellen (nur mit Internet): Börsenpreise von Energy-Charts.info (Fraunhofer ISE), Wetter von Open-Meteo.com (CC BY 4.0). Ist Energy-Charts nicht erreichbar, holt sie die Börsenpreise von SMARD der Bundesnetzagentur (CC BY 4.0, Bundesnetzagentur | SMARD.de). Energy-Charts gibt die Lizenz der Preise je Gebotszone mit; die Karte zeigt genau diesen Text. Je nach Zone sind die Preise frei nutzbar (z. B. CC BY 4.0, Bundesnetzagentur | SMARD.de) oder nur für private und interne Nutzung – für die Steuerung des eigenen Hauses genügt das. Abgefragt werden 10 feste Orte in Deutschland; es werden keine Daten deines Hauses gesendet.

**Automatischer Ziel-Ladezustand** (Schalter *Netzladen Ziel-Ladezustand automatisch*, nur vorausschauend):
- Der Regler *Ziel-Ladezustand* wird zum **Höchstwert**. Die Planung sucht in 5-%-Schritten das niedrigste Ziel, das laut Prognose genauso viel teuren Netzstrom vermeidet wie der Höchstwert. Mehr zu laden brächte nur Netzstrom, den die Sonne am nächsten Tag ohnehin liefert.
- Gesucht wird höchstens alle 15 min oder wenn sich Preise, Höchstwert, Ladezustand oder Vorsicht ändern. Die Rechenzeit steht im Attribut `target_auto_ms` des Plan-Sensors.
- Jede Änderung steht mit **Begründung** im Protokoll, zum Beispiel: „Mit diesem Ziel reicht der Speicher laut Prognose ohne teuren Netzstrom, bis PV ihn wieder füllt (PV-Prognose 7,6 kWh) … Mit 65 % kämen 1,4 kWh mehr zu teuren Zeiten aus dem Netz.“ Stufe 3 des Protokolls zeigt alle Zahlen dahinter.
- Die Ladezustandsprognose der Karte zeigt das automatische Ziel (gestrichelt), den Höchstwert (gepunktet) und dazwischen beige die **reservierte PV-Speicherung**.

**Kostenmaßstab** (Regler *Netzladen Einspeisevergütung*, 0 = aus): Ist eine Einspeisevergütung eingetragen, nimmt das automatische Ziel unter allen Stufen die **günstigste**: Kosten des Netzladens + späterer Netzbezug zu teuren Zeiten − Vergütung für PV, die bei vollem Speicher eingespeist wird. So lädt die Planung nachts nicht teuer, wenn der Strom am nächsten Tag für wenige Cent eingespeist werden müsste. Die Begründung nennt die Kosten des gewählten Ziels und der Nachbarn.

**Fehlladung und Vorsicht lernen** (Schalter *Netzladen Vorsicht lernen*, Standard an):
- **Fehlladung** je Tag = der kleinere Wert aus „nachts aus dem Netz in den Speicher geladen“ (12 Uhr des Vortags bis 12 Uhr) und „PV am Tag eingespeist, weil der Speicher voll war“ (Ladezustand ≥ 98 %). Die Karte zeigt die letzten Tage und die Summe über 14 Tage.
- **Engpass** je Tag = Netzbezug, während der Speicher an seiner Entladegrenze stand.
- Nach jedem Tag passt die Integration die **Vorsicht** an: nach einer Fehlladung (ab 0,5 kWh) ohne Engpass eine Stufe weniger, nach einem Engpass (ab 1 kWh) ohne Fehlladung eine Stufe mehr. Vorsicht 1,0 = wie eingestellt; sie sinkt höchstens bis 0,4. Weniger Vorsicht verkleinert den Verbrauchszuschlag (Zuschlag × Vorsicht) und rechnet mit einer PV-Prognose zwischen P25 und P50 statt mit der vorsichtigen P25.
- Jede Anpassung steht mit Grund im Protokoll. Aus = Verbrauchszuschlag und PV-Prognose wie eingestellt.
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

**Mindestfüllstand (seit 3.9.5):** Im Experten-Dashboard stellst du zwei Untergrenzen ein, beide 10–80 %: *Mindestfüllstand netzgekoppelt* (0x3644) und *Mindestfüllstand Inselbetrieb* (0x3645, Entladegrenze bei Netzausfall). Beide werden in den Wechselrichter geschrieben, sobald der Expertenmodus entsperrt ist. Die berechnete und die manuelle Reserve gehen nie unter den Mindestfüllstand netzgekoppelt und nie unter 10 %; eine kleinere manuelle Reserve wird angehoben. Die Reserve rechnet ab dem Mindestfüllstand Inselbetrieb (verfügbar bei Netzausfall = Ladestand − Inselgrenze). Die Netzlade-Karte zeigt beide Werte. Es gilt weiter die Regel netzgekoppelt > Inselbetrieb + 5 %.

**Ziel:** Genug Energie für einen Stromausfall zurückhalten.

**Prinzip:** Reserve (kWh) = (Entladegrenze netzparallel 0x3644 − Inselgrenze 0x3645) × Kapazität. Unterhalb der Entladegrenze netzparallel entlädt der Speicher im Netzbetrieb nicht weiter; der Rest steht bei Stromausfall bereit.

**Automatisch (Vorschau):** Erreicht die Dunkelflaute-Wahrscheinlichkeit die *Dunkelflaute-Schwelle*, zeigt die Karte die Reserve für 12 h des gelernten Nachtverbrauchs × 1,2. Es wird noch nichts geschrieben.

**Von Hand:** Schalter *Backup-Reserve automatisch* aus, Regler *Backup-Reserve manuell* setzen (5–95 %, die Karte zeigt die kWh). Die Integration schreibt 0x3644 und prüft die Schutzregeln (Wert > Inselgrenze + 5 und < Ladegrenze − 5). Ändert ein anderes System den Wert, schreibt sie nach 10 min neu, bei weiteren Änderungen in doppelt so langen Abständen bis 6 h.

**Reserve füllen:** Liegt die neue Reserve über dem Ladezustand, lädt das Netzladen die fehlende Energie bis zur Frist aus dem Netz (Schalter *Netzladen Reserve füllen*, siehe 4.1). Der Wechselrichter selbst lädt unterhalb von 0x3644 nicht nach, außer in der Betriebsart Backup.

**Backup-Modus** (Schalter *Backup-Modus*, Regler *Reserve im Backup-Modus*): schaltet die Betriebsart 0x3647 auf Backup (Wert 2) und schreibt die Reserve 0x3651 (mindestens 10 %). Aus stellt die vorherige Betriebsart wieder her. Läuft gerade ein Netzladefenster, merkt sich die Integration den Wunsch und stellt ihn nach dem Fenster ein. Die Karte zeigt für jede Grenze mit ✓, ⚠ oder ✗ und Uhrzeit, ob der Wechselrichter den Wert bestätigt hat.

**Erwartetes Verhalten:** Zurück auf *automatisch* bleibt der zuletzt geschriebene Wert im Wechselrichter stehen. Ohne *Schreiben erlauben* zeigt die Karte „Schreiben ist ausgeschaltet“.

**Rückmeldung des Wechselrichters** (Netzladen-Karte, unter der Reserve): Netzbetrieb oder Inselbetrieb (Stromausfall, aus dem Betriebszustand 0x4004, alle 15 s), die aktive Betriebsart (0x4022, mit Hinweis, wenn sie von der eingestellten 0x3647 abweicht), ein Balken mit Ladezustand, Inselgrenze und Reserve sowie die bei Stromausfall verfügbare Energie ((Ladezustand − Inselgrenze) × Kapazität). Darunter Soll und Ist von 0x3644, 0x3645, 0x3646 und 0x3651 (alle 5 min gelesen, nach jedem Schreiben sofort zurückgelesen): ✓ mit Uhrzeit = geschrieben und bestätigt, ✗ = der Wechselrichter meldet einen anderen Wert (mit Grund), „gelesen“ = ohne Sollvorgabe. Dazu der Binärsensor *Backup-Reserve nicht bestätigt* (Problem, solange Soll ≠ Ist), der Sensor *Verfügbare Notstromenergie* und Ereignisse im Aktivitätsprotokoll („Stromausfall – Inselbetrieb“, „Netz wieder da“ mit Dauer, Reserve geschrieben, Reserve abweichend); die Übersichtskarte hinterlegt den Inselbetrieb im Diagramm.

### 4.5 Solarprognose

**Ziel:** Die bestmögliche PV-Prognose für 48 h in 15-Minuten-Schritten, die sich selbst an Winter, Sommer und deine Anlage anpasst.

**Prinzip:**
1. **Quellen** (eigene Abrufe): Open-Meteo DWD ICON (Einstrahlung auf die Modulfläche), Forecast.Solar Public (heute und morgen), Solcast Hobbyist (optional, höchstens 8 Abrufe am Tag). Die Satelliten-Einstrahlung dient als gemessene Referenz.
2. **Fehler je Quelle:** Jede Prognose wird mit ihrer Vorlaufzeit (0–6 h, 6–24 h, 24–48 h) archiviert und mit der gemessenen PV verglichen. Fehler zählen relativ zur Klarhimmel-Energie, damit Winter und Sommer gleich wiegen. Gedächtnis: Halbwertszeit 21 Tage.
3. **Metaprognose:** Jede Quelle wird mit ihrem gelernten Faktor korrigiert und mit 1 / Fehlervarianz gewichtet. Die genaueste Quelle bekommt das größte Gewicht. Ergebnis: P10 … P90.
4. **Anlagenmodell:** Ein Kalman-Filter vergleicht gemessene PV mit der Satelliten-Einstrahlung und schätzt die **wirksame Spitzenleistung** (Modulleistung × Systemverluste). Nach einem Jahr kommt der Trend (Alterung) dazu. Eine Verschattungskarte nach Sonnenstand sammelt den Rest. Schnee oder Ausfall werden verworfen.
5. **Übergabe:** P50 an die Prognose-Schnittstelle, P25 an das vorausschauende Laden. Ein externes `set_forecast` der letzten 6 h wird an der Prognose-Schnittstelle nicht überschrieben; das vorausschauende Laden nutzt trotzdem die eigene P25.

**Signalfluss:** Der Prognoseweg (orange) berechnet aus den Quellen alle 5 Minuten die Metaprognose neu und gibt sie nach neuen Daten weiter, spätestens alle 15 Minuten. Der Lernweg (grün) vergleicht sie mit der Messung und stellt Gewichte und Anlagenmodell nach.

![Solarprognose: Signalfluss](../images/diagram-solar.de.svg)

**So funktioniert die Gewichtung:** Jede Quelle wird zuerst um ihre bekannte Neigung zum Über- oder Unterschätzen korrigiert (Faktor *a*). Danach zählt sie umso mehr, je kleiner ihre Fehler zuletzt waren: Gewicht = 1 / σ². Eine Quelle mit halb so großem Fehler bekommt das vierfache Gewicht.

Rechenbeispiel für eine Viertelstunde (Klarhimmel-Leistung 4 kW, Zahlen erfunden):

| | Forecast.Solar | Open-Meteo |
|---|---|---|
| Rohprognose | 2,0 kW | 2,4 kW |
| Faktor *a* (gelernt) | 0,90 | 1,05 |
| korrigiert | 1,80 kW | 2,52 kW |
| Fehler σ (Anteil der Klarhimmel-Leistung) | 15 % | 20 % |
| Gewicht 1/σ² | 44 | 25 |
| Anteil | 64 % | 36 % |

- **P50** = (44 × 1,80 + 25 × 2,52) / 69 ≈ **2,06 kW**.
- **Band:** Streuung der besten Quelle: 15 % × 4 kW = 0,6 kW. Mit ±1,28 σ: **P10 ≈ 1,29 kW**, **P90 ≈ 2,83 kW**.

**Wie *a* und σ² gelernt werden:** Ist eine Viertelstunde vorbei, vergleicht die Integration jede Prognose mit der gemessenen Energie. *a* ist der Faktor, mit dem die Prognose im Mittel am besten zur Messung passt (Kleinste-Quadrate-Gerade durch den Nullpunkt), begrenzt auf 0,5–1,6. Sagt eine Quelle dauerhaft 10 % zu viel voraus, landet *a* bei etwa 0,9. σ² ist die Streuung des Fehlers, der nach der Korrektur mit *a* bleibt.

**Regeln dahinter:**
1. **Fair über die Jahreszeiten:** Alle Fehler werden durch die Klarhimmel-Energie der Viertelstunde geteilt. 0,2 kWh daneben im Dezember wiegt so viel wie 0,8 kWh daneben im Juni, wenn beides 20 % des Möglichen ist.
2. **Aktuell statt ewig:** Ältere Viertelstunden verlieren an Gewicht. Nach 21 Tagen zählt eine nur noch halb, nach 42 Tagen ein Viertel. Das Vergessen läuft nach Uhrzeit, Nächte unterbrechen es nicht.
3. **Vorsichtiger Start:** Eine neue Quelle beginnt mit angenommener Streuung 20 % und *a* = 1. Das zählt wie 20 Viertelstunden. Ein einzelner Glückstreffer macht sie nicht zum Favoriten.
4. **Getrennt nach Vorlauf:** Jede Quelle hat drei Statistiken (0–6 h, 6–24 h, 24–48 h). Eine Quelle kann für heute Nachmittag führen und für übermorgen kaum zählen.
5. **Band zuerst bewusst breit:** Die Quellen nutzen ähnliche Wettermodelle und liegen oft gemeinsam daneben. Darum gilt zuerst die Streuung der besten Quelle. Ab 50 bewerteten Viertelstunden in derselben Vorlaufklasse gilt die gemessene Streuung der Metaprognose selbst, nie schmaler als etwa 71 % (√0,5) der besten Quelle. Das Band ist nach oben auf das 1,3-Fache der Klarhimmel-Leistung begrenzt (mindestens aber P50).
6. **Nicht gelernt** werden Viertelstunden mit Sonnenhöhe unter 5° oder fast ohne mögliche Energie.

Technische Beschreibung mit Formeln und Codestellen: [SOLAR_FORECAST.md](https://github.com/copperowl-at-dusk/SAJH2StorageHEMS/blob/main/custom_components/ampere_modbus/SOLAR_FORECAST.md).

**Restfehler und gelernte Korrektur (seit 3.9.0):**
- **Restfehler-Analyse:** Jede fertige Viertelstunde vergleicht die Prognose vom Vortag (P50, ohne Korrektur) mit der gemessenen PV. Die Abweichung in % der Klarhimmel-Energie wird nach Tageszeit, Sonnenhöhe, Monat, Himmel (bedeckt, wechselhaft, klar) und Temperatur gesammelt (Gedächtnis 60 Tage). Liegt eine Gruppe mit mindestens 30 Werten im Mittel mindestens 5 % daneben und klar außerhalb des Zufalls (mehr als zwei Standardfehler), zeigt die Karte einen **Hinweis**, z. B. „12–13 Uhr: unterschätzt um 8 %“. So erkennst du systematische Fehler, etwa Verschattung zu bestimmten Zeiten oder eine zu hoch angesetzte Leistung bei Hitze.
- **Wirksame Leistung:** Die Anlagen-Kachel zeigt die gelernte Spitzenleistung auch in % der Nennleistung. Ein Wert deutlich unter 100 % über Monate deutet auf Verluste (Verschmutzung, Defekt, Alterung); den Trend pro Jahr zeigt die Drift nach einem Jahr Daten.
- **Gelernte Korrektur:** Ein kleines neuronales Netz (8 Eingänge: Prognose im Verhältnis zum Klarhimmel, Sonnenhöhe, Sonnenstand zur Modulfläche, Jahreszeit, Tageszeit, Temperatur; 8 verdeckte Knoten) lernt aus denselben Viertelstunden, wie weit die Prognose danebenliegt. Es ist selbst geschrieben, ohne Fremdbibliotheken.
- **Nur wenn es nachweislich hilft:** Das Netz wird vor jedem Lernschritt geprüft (es kennt die Viertelstunde noch nicht). Genutzt wird die Korrektur erst nach 60 Tagen mit Daten und nur, solange sie den mittleren Fehler um mindestens 3 % senkt. Sie verschiebt das ganze Band und ist auf ±30 % der Klarhimmel-Energie begrenzt. Wird sie aktiv oder wieder abgeschaltet, steht das mit Begründung im Protokoll.
- **Abschalten:** *Konfigurieren* → *Solarprognose* → *Gelernte Korrektur der Prognose*. Die Restfehler-Analyse läuft immer.
- **Einordnung:** Das Netz ist ein lernendes Modell und damit der erste KI-Baustein im Sinne des EU AI Act; es beeinflusst nur die Prognose, nie direkt einen Schreibvorgang. Die Einordnung steht in [Anhang C](#14-anhang-c--künstliche-intelligenz-und-eu-ai-act).

**Statusampel je Quelle:** grün = aktuell · gelb = nicht aktuell, wird weiter genutzt · rot = nicht abrufbar, wird nicht genutzt · grau = aus. Nur grüne und gelbe Quellen fließen ein.

**Erwartetes Verhalten:** Nach der ersten eingerichteten Quelle arbeitet die Prognose. In den ersten Tagen sind alle Gewichte ähnlich; mit der Zeit setzt sich die genaueste Quelle durch. Die Karte zeigt gestrichelt die Tagesprognose (6–24 h Vorlauf) über der gemessenen PV und die Abweichung.

### 4.6 Aktivitätsprotokoll und Übersicht

Jede Entscheidung landet mit Begründung im Aktivitätsprotokoll (180 Tage, übersteht Neustarts): Netzladen gestartet und angepasst (der Plantext nennt den Anlass: Preis, Reserve oder Halten), beendet (mit Grund: Plan, Fehler, anderes System, Steuerung aus, Neustart); Tagesentscheidung, Bremse und Freigabe der Solarverschiebung; Lernschritte; Übernahme durch ein anderes System; Probleme. Die Übersichtskarte zeigt dazu PV, Haus, Batterie und Netz über 12/24/48 h mit hinterlegten Lade- und Bremsphasen. Mit ◀ und ▶ oder dem Datumsfeld lassen sich frühere Zeiträume ansehen; ältere Tage ohne Detailwerte erscheinen als Stundenwerte aus der Langzeitstatistik. Dasselbe gilt für den SOH-/Temperaturverlauf der Batteriekarte und den Reserve-/Dunkelflaute-Verlauf der Netzladekarte. In der Solarkarte geht das tageweise für die letzten 30 Tage, mit Messung gegen die damalige Prognose. Seit 3.5.0 hat das Protokoll einen **eigenen Tab** („Protokoll“, ganz rechts) mit drei **Detailstufen**: Stufe 1 *Ergebnisse* (was passiert ist, mit den wichtigsten Zahlen), Stufe 2 *Begründung* (dazu der Grund in Worten), Stufe 3 *Zustandsdaten* (dazu alle Variablen und Zwischenergebnisse, die zur Entscheidung geführt haben, als `Name = Wert`). Jede Variable ist in [Anhang B](#13-anhang-b--variablen-im-protokoll) erklärt; in der Karte führt ein Tipp auf den Namen direkt zur Erklärung. Der Browser merkt sich die gewählte Stufe. Seit 3.14.0 zeigt der Tab Zeiträume von 12 h bis 30 Tage und reicht mit ◀ und dem Datumsfeld 180 Tage zurück; ältere Einträge lädt die Karte bei Bedarf nach. Ein **Filter** zeigt nur *Netzladen*, *Solar*, *System* oder *Warnungen*, das **Suchfeld** findet Wörter in Titel, Begründung und Variablen (mehrere Wörter: alle müssen vorkommen; Esc leert das Feld). So bleibt jede Regel nachvollziehbar.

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

### 4.9 Schattenbilanz des Speichers (nur zur Information)

**Ergebnis auf einen Blick:** Die Tagesbilanz-Karte zeigt, wie viel Netz- und PV-Strom im Speicher steckt und wohin er geht – heute, im Monat, im Jahr. Die Zeile „Speicher ins Netz“ muss 0 bleiben; sonst erscheint eine Warnung.

**Prinzip:** Bei jeder Abfrage des Wechselrichters (etwa alle 15 s) werden nur gleichzeitige Flüsse einander zugeordnet, in derselben Reihenfolge wie bei der Abgrenzungsoption der MiSpeL-Festlegung, aber feiner als deren Viertelstunden:
- Netzbezug wird zuerst der Speicherladung zugeordnet: *aus dem Netz geladen* = min(Netzbezug, Ladung); der Rest der Ladung ist *aus PV geladen*.
- Einspeisung wird zuerst der Speicherentladung zugeordnet: *Speicher ins Netz* = min(Einspeisung, Entladung); der Rest der Entladung versorgt das Haus.
- Der Rest der Einspeisung ist *PV ins Netz eingespeist* = Einspeisung − Speicher ins Netz.
- Der Speicherinhalt wird in zwei Teilen geführt (Netz, PV). Beim Entladen wird aus beiden anteilig genommen (Mischspeicher); nach jeder Viertelstunde werden beide auf den gemessenen Inhalt (Ladezustand × Kapazität) skaliert, so verteilen sich die Verluste anteilig.
- Beispiel: Speicher nachts aus dem Netz voll geladen, mittags PV-Überschuss. Der Speicher lädt und entlädt dabei nicht, also bleibt *Speicher ins Netz* bei 0 – die Einspeisung ist reiner PV-Strom. Der Netzstrom bleibt im Speicher, bis das Haus ihn verbraucht.
- Dazu die Einspeisung des Jahres im Vergleich zur Pauschalgrenze 500 kWh je kWp.

**Sensoren:** *Netzanteil im Speicher (Schattenbilanz)* in % und sechs Zähler für die Langzeitstatistik: *Speicher aus dem Netz geladen*, *Speicher aus PV geladen*, *Haus aus gespeichertem Netzstrom versorgt*, *Haus aus gespeichertem PV-Strom versorgt*, *PV ins Netz eingespeist*, *Speicher ins Netz eingespeist*.

**Start und Aktualisierung (seit 3.9.1):** Beim ersten Start rechnet die Bilanz einmal rückwirkend aus dem Verlauf, den Home Assistant für die Leistungen *Batterie* und *Netz* der Integration gespeichert hat (Standard 10 Tage, im Abfragetakt). Danach bewegen sich Karte und Zähler bei jeder Abfrage; die laufende Viertelstunde wird gleich mitgezählt. Woher der Speicherinhalt am Anfang des Verlaufs stammt, ist unbekannt – er zählt als PV. Fehlt der Verlauf (Recorder aus oder Entitäten ausgeschlossen), zählt die Bilanz ab dem Update.

**Toleranz (seit 3.9.4):** Ein Wechselrichter, der auf null Netzbezug regelt, schwingt bei Lastsprüngen kurz über (z. B. wenn der Wasserkocher abschaltet): Für einige Sekunden geht etwas Speicherstrom ins Netz. Gleichzeitige Einspeisung und Entladung bis **0,1 kW je Abfrage** zählt deshalb als *davon in der Toleranz* und nicht als *Speicher ins Netz*. Die Warnung erscheint erst, wenn an einem Tag mehr als **0,1 kWh** und zugleich mehr als **1 % der Entladung** aus dem Speicher ins Netz gehen. Alle drei Werte sind in den Optionen einstellbar; es sind eigene Festlegungen, keine Norm. Die Karte zeigt außerdem, wie oft und wie lange am Tag Speicherstrom ins Netz ging – kurze Einzelereignisse sprechen für Überschwingen, lange für eine andere Ursache. Nach einer Änderung des Totbands rechnet die Bilanz einmal neu aus dem Verlauf.

**Rechtlicher Rahmen (Stand 31.12.2026, keine Rechtsberatung):** Die MiSpeL-Festlegung der Bundesnetzagentur (Az. 618-25-02 vom 01.10.2026, wirksam seit 21.10.2026) erlaubt gemischt beladene Speicher mit der Abgrenzungs- oder der Pauschaloption. Beide gelten nur in der Direktvermarktung, nicht bei fester Einspeisevergütung; abgerechnet wird nur mit mess- und eichrechtskonformen Zählern; bis 30.09.2027 braucht es das Einverständnis von Netz- und Messstellenbetreiber; die Pauschaloption startet erst nach der EU-Beihilfegenehmigung. Die Schattenbilanz ersetzt keine dieser Messungen – sie macht die Mengen sichtbar.

**Speicher nie ins Netz:** Die Integration enthält keine Einstellungen, mit denen der Speicher ins Netz entladen werden könnte. Als Betriebsart schreibt sie nur Eigenverbrauch, Zeitsteuerung und Backup; meldet der Wechselrichter eine andere Betriebsart, startet das Netzladen nicht.

---

### 4.10 Signalanalyse (Prognose gegen Ist)

**Wofür:** Die Seite *Signalanalyse* im Dashboard zeigt je System, wie gut die Prognosen sind und wie sie sich mit dem Lernen verbessern: Solar, Hausverbrauch, Strompreis, Speicher und Netz, Solarverschiebung und Bilanz.

**Was gespeichert wird (Signalarchiv):**
- je Viertelstunde der **Ist-Wert** (Mittel der Minutenwerte): PV, Haus, Batterie (+ Laden), Netz (+ Bezug), Ladezustand, Tarifpreis, Netzanteil im Speicher;
- die **Prognose**, wie sie **24 h, 6 h und 1 h vorher** für diese Viertelstunde galt: PV (mit Spanne 10–90 % bei 24 h), Hausverbrauch, Preis (mit Spanne), Ladezustand, geplantes Netzladen;
- die **Zustände**: Netzladen (wartet, geplant, lädt, hält …), gelernte Korrektur, Güte und Nutzung der Preisschätzung, Niveaukorrektur, Ziel automatisch, Reserve, Vorsicht, Solarverschiebung, Tagestyp, Abwesenheit.
- 180 Tage, danach wird der älteste Tag gelöscht. Beim ersten Start füllt die Integration die Ist-Werte einmal aus der HA-Statistik nach (5-Minuten-Werte der letzten Tage, davor stündlich). Prognosen von früher gibt es nicht: Der Vergleich füllt sich ab dem Update.

**Bedienung:** Zeitraum 1, 3, 7 oder 30 Tage; ◀ ▶, Datumsfeld oder Wischen über ein Diagramm verschieben das Fenster zwischen *jetzt − 180 Tage* und *jetzt + größter Prognosehorizont*; *Jetzt* springt zurück. „Jetzt“ ist immer eine rote senkrechte Linie; rechts davon zeigt eine breite, blasse Linie die aktuelle Prognose. Die Vorläufe 24 h, 6 h und 1 h lassen sich ein- und ausblenden (lange Striche, kurze Striche, Punkte). Antippen zeigt die Werte dieser Viertelstunde.

**Lernverhalten ablesen:** Unter jedem Diagramm steht je Vorlauf der **mittlere Fehler** und die **Verzerrung** (Prognose minus Ist) im sichtbaren Zeitraum. Sinkt der Fehler über die Wochen, lernt das System; eine Verzerrung zeigt einen systematischen Fehler (z. B. Preisniveau). Die Statusbalken darunter zeigen, wann welcher Baustein wirkte, etwa ab wann die gelernte Korrektur aktiv ist.

## 5. Alle Einstellungen und ihre Wirkung

### 5.1 Optionen der Integration (Konfigurieren)

Die Optionen öffnen sich als Menü mit drei Teilen; jeder wird für sich gespeichert.

**Verbindung, Anlage und Netzladen**

| Einstellung | Wirkung | Standard |
|---|---|---|
| Name | Gerätename und Präfix der Entitätsnamen | SAJ H2 |
| IP-Adresse, Modbus-TCP-Port, Unit-ID | Verbindung zum Wechselrichter | –, 502, 2 |
| Abfrageintervall | Sekunden zwischen zwei Abfragen; kürzer = schneller, aber mehr Last | 15 s |
| Batterie-Nennkapazität | genutzt, wenn der Wechselrichter keine Kapazität meldet | 16 kWh |
| Wechselrichter-Nennleistung | Umrechnung der Prozent-Leistungsgrenzen in kW | 6 kW |
| PV-Nennleistung | Bezug der Einspeisegrenze der Solarverschiebung und Startwert der Solarprognose | 8 kW |
| Alle Register lesen | erweiterte Registertabelle, gestaffelt und KiwiGrid-verträglich | ein |
| **Schreiben erlauben** | Betriebsregister dürfen geschrieben werden; ohne dies plant alles nur | **aus** |
| Expertenmodus | Geräteeinstellungen (Batterie aus dem Ruhezustand wecken, Neustart, Fehlerhistorie löschen) schreibbar – nur nach Eingabe des Expertenpassworts im Dashboard „Experte“ (15 min); beim Einschalten legst du das Passwort fest (mind. 8 Zeichen, gespeichert wird nur ein Hash) Das Passwort bleibt beim Ausschalten gespeichert; ändern lässt es sich nur mit dem bisherigen (Option *Expertenpasswort ändern*). Vergessen: Integration entfernen und neu einrichten. | aus |
| **Schreiben nur durch Administratoren** | Nutzer ohne Admin-Rechte können alles sehen, aber nichts ändern, was in den Wechselrichter schreibt; Automationen sind nicht betroffen | **an** |
| Tibber-Zuhause | Spitzname des Zuhauses (leer = erstes) | – |
| PV-Prognose-Sensor | Ersatz für die 24-h-PV-Summe, wenn keine Zeitreihe da ist | – |
| Abwesenheitskalender | Termine markieren Abwesenheit | – |
| Kalender Mehrbedarfe | Termine markieren Zeiten mit mehr Verbrauch (Feiern, Vorbereitung) | – |
| PV-Einspeisegrenze, Grundlast, flexible Last, max. Speicher-Ladeleistung, Sicherheitsreserve Abregelung | gespeichert, noch ohne Wirkung (für spätere Steuerfunktionen) | – |

Alle Leistungen in den Optionen werden in kW eingegeben.

Beide Kalender sind **optional**. Ohne Kalender, mit gelöschtem Feld oder wenn ein verknüpfter Kalender fehlt, läuft alles normal weiter: Es gibt dann keine Abwesenheit und keinen Mehrbedarf, und die Tagesbilanz-Karte zeigt „Kalender … nicht gefunden“. Leert man das Feld in den Optionen, wird die Verknüpfung entfernt.

**Solarprognose**

| Einstellung | Wirkung | Standard |
|---|---|---|
| Eigene Solarprognose an | startet Abrufe, Lernen und Übergabe | an (im Schritt vorgeschlagen) |
| Modulneigung | 0 = flach, 90 = senkrecht | 35° |
| Modulausrichtung | 0 = Süd, −90 = Ost, 90 = West | 0° |
| Open-Meteo, Forecast.Solar | Quellen ohne Konto | beide an |
| Gelernte Korrektur der Prognose | neuronales Netz, nur genutzt, wenn es den Fehler nachweislich senkt (siehe 4.5) | an |
| Prognose im Feld *PV-Prognose-Sensor* eintragen | trägt den eigenen Sensor als Ersatzwert ein | an, wenn das Feld leer ist |

Eine Änderung von Neigung, Ausrichtung oder PV-Nennleistung setzt das Gelernte der Solarprognose zurück; Solcast bleibt erhalten.

**Solcast hinzufügen:** Kostenloses Hobbyist-Konto anlegen, Dachfläche im Solcast-Toolkit eintragen, API-Schlüssel einfügen. Der Schlüssel wird sofort geprüft, danach wählst du die Dachfläche. Leerer Schlüssel entfernt Solcast.

### 5.2 Entitäten zum Bedienen

**Netzladen**

| Entität | Wirkung | Bereich, Standard | Im Protokoll |
|---|---|---|---|
| Netzladen Modus | Aus · Preisgrenze · Automatisch | Aus | [`mode`](#v-mode) |
| Netzladen Steuerung | schreibt den Plan in Ladefenster 7 | aus | – |
| Netzladen vorausschauend | Ladezustand vorausrechnen statt Lücke zum Ziel füllen | aus | – |
| Netzladen Preisgrenze | Schwelle im Modus *Preisgrenze* | −20 … 100 ct/kWh, 22 | [`threshold`](#v-threshold) |
| Netzladen Ziel-Ladezustand | Obergrenze der Netzladung | 10 … 100 %, 80 | [`target_soc`](#v-target_soc), [`max`](#v-max) |
| Netzladen Ladeleistung höchstens | Obergrenze der Leistung im Ladefenster (mit *Leistung anpassen* je Intervall darunter) | 0,5 … 20 kW, 3 | [`kw`](#v-kw), [`pct`](#v-pct) |
| Netzladen Leistung anpassen | volle Leistung im günstigsten Intervall, gleich teure teilen sich die Leistung (mind. 20 % der Nennleistung) | an | [`kw`](#v-kw), [`pct`](#v-pct) |
| Netzladen Mindestabstand | Vorteil, den ein Intervall mindestens bringen muss | 0 … 30 ct/kWh, 5 | [`threshold`](#v-threshold) |
| Netzladen Wirkungsgrad | Verluste beim Laden und Entladen | 60 … 100 %, 90 | [`threshold`](#v-threshold) |
| Netzladen PV-Anrechnung | Anteil der PV-Prognose, der das Ziel senkt | 0 … 100 %, 50 | [`target_soc`](#v-target_soc), [`pv_kwh`](#v-pv_kwh) |
| Netzladen Preiszuschlag | fester Aufschlag auf jeden Tibber-Preis | −20 … 40 ct/kWh, 0 | [`price`](#v-price) |
| Netzladen Verbrauchszuschlag | Sicherheitszuschlag auf den gelernten Verbrauch | 0 … 50 %, 10 | [`margin_pct`](#v-margin_pct) |
| Netzladen Ziel-Ladezustand automatisch | Ziel aus der Prognose; *Ziel-Ladezustand* wird zum Höchstwert (nur vorausschauend) | aus | [`frm`](#v-frm), [`to`](#v-to), [`case`](#v-case) |
| Netzladen Vorsicht lernen | passt Verbrauchszuschlag und PV-Prognose nach Fehlladung und Engpass an | an | [`caution`](#v-caution), [`why`](#v-why), [`mis_kwh`](#v-mis_kwh) |
| Netzladen Einspeisevergütung | Kostenmaßstab für das automatische Ziel (0 = aus) | 0 … 50 ct/kWh, 0 | [`feedin_ct`](#v-feedin_ct), [`cost_eur`](#v-cost_eur) |
| Netzladen Reserve füllen | lädt eine angehobene Reserve aus dem Netz, unabhängig vom Preis | an | [`window`](#v-window) |
| Netzladen Reserve erreichen in | Zeit ab dem Anheben der Reserve | 1 … 48 h, 12 | – |
| Netzladen Höchstpreis Reserve | kein Reserve-Laden über diesem Preis (0 = ohne Grenze) | 0 … 100 ct/kWh, 0 | – |
| Netzladen Halten in Billigphasen | hält die Ladung in günstigen Intervallen, wenn es sich lohnt (nur vorausschauend) | an | [`window`](#v-window) |
| Preisprognose aus dem Internet | holt Börsenpreise und Wetter für die eigene Preisprognose; aus = nur eigene Preise | an | – |
| Preisprognose im Plan nutzen | bewertet die Stunden nach den bekannten Preisen mit der vorsichtigen Schätzung (nur mit belegter Güte) | aus | – |

**Solarverschiebung**

| Entität | Wirkung | Bereich, Standard | Im Protokoll |
|---|---|---|---|
| Solarverschiebung Modus | Aus · Automatisch | Aus | [`shift`](#v-shift), [`day_type`](#v-day_type) |
| Solarverschiebung Steuerung | schreibt die Bremse in 0x364D | aus | – |
| Solarverschiebung Bremsleistung | Ladeleistung während der Bremse | 0,2 … 6 kW, 1 | [`kw`](#v-kw), [`pct`](#v-pct) |
| Solarverschiebung späteste Freigabe | Uhrzeit, ab der nie mehr gebremst wird | 11 … 16 h, 14 | [`release_at`](#v-release_at) |
| Solarverschiebung Einspeisegrenze | Freigabe, wenn die Einspeisung diesen Anteil der PV-Nennleistung erreicht | 30 … 100 %, 60 | [`reason`](#v-reason) |
| Solarverschiebung Lernstand zurücksetzen | löscht Versatz und Verlauf | Knopf | [`how`](#v-how) |

**Backup-Reserve und Tagesbilanz**

| Entität | Wirkung | Bereich, Standard | Im Protokoll |
|---|---|---|---|
| Backup-Reserve automatisch | an = berechnete Vorschau, aus = Wert von Hand wird geschrieben | an | – |
| Backup-Modus | Betriebsart Backup (0x3647 = 2) ein/aus | aus | [`mode`](#v-mode) |
| Reserve im Backup-Modus | Reserve im Backup-Modus (0x3651) | 10 … 100 % | [`soc`](#v-soc) |
| Backup-Reserve manuell | Entladegrenze netzparallel in % | 5 … 95 % | [`target`](#v-target), [`actual`](#v-actual) |
| Dunkelflaute-Schwelle | ab dieser Wahrscheinlichkeit erhöht die Vorschau die Reserve | 0 … 100 %, 50 | – |
| Tagesbilanz neu anlernen | alle gelernten Tage verwerfen und neu auswerten | Knopf | [`how`](#v-how) |
| Uhrzeit synchronisieren · Uhrzeit abrufen | Uhr des Wechselrichters stellen bzw. lesen | Knöpfe | – |

**Wichtige Sensoren:** Netzladen Plan · Solarverschiebung · Tagesbilanz · Nachtbedarf · Backup-Reserve · Verfügbare Notstromenergie · Backup-Reserve nicht bestätigt · PV-Prognose 24 h · Dunkelflaute-Wahrscheinlichkeit · Solarprognose 24 h · Wirksame Spitzenleistung · Aktivitätsprotokoll · Batteriezustand · Uhrzeitabweichung Wechselrichter · vier Fluss-Sensoren (PV, Batterie, Netz, Haus).

### 5.3 Register und Schutzregeln

- **op** – Betriebsregister (Fenster, Grenzen, Betriebsart): schreibbar mit *Schreiben erlauben*.
- **expert** – Geräteeinstellungen: nur im Expertenmodus und erst nach Eingabe des Expertenpassworts; die Freigabe gilt 15 min, ein Neustart sperrt wieder; nach 5 falschen Versuchen 15 min Pause. Automationen können den Expertenmodus nicht entsperren.
- **Plausibilität:** Meldet der Wechselrichter für eine Experteneinstellung einen Wert außerhalb des dokumentierten Bereichs, nutzt dieses Gerät das Register vermutlich nicht; es wird dann nicht geschrieben.
- **Nur lesen – Batteriegrenzen:** Lade- und Entladeschlussspannung, Unterspannungswarnung, Überspannungsschutz, Lade- und Entladestromgrenze, Kapazität sowie Erhaltungs- und Ausgleichsladespannung (0x3652–0x3659, 0x3664/0x3665). Das SAJ-Protokoll führt sie für Blei-Säure, die SAJ-App nutzt sie aber auch für Hochvolt-Lithiumbatterien. Sie gehören dem BMS und dem Installateur und werden nur angezeigt; ändern nur über die SAJ-App.
- **Nur lesen – Inselbetrieb:** 0x3668–0x366A werden als Rohwerte angezeigt. Die Bedeutung von 0/1 beschreibt das Protokoll nicht; manche Geräte melden 0 V und 0 Hz, obwohl Notstrom (UPS) in der App eingeschaltet ist. Notstrom wird in der SAJ-App geschaltet.
- **Nicht enthalten – PV/MPPT:** PV-Start- und Abschaltspannung, MPPT-Spannungsbereich und Suchintervall (0x3678–0x367C) gehören zur Auslegung der PV-Strings und zum Installateur und sind nicht Teil der Integration.
- **Vorgaben des Netzbetreibers** (op, mit Bestätigung): max. Netzbezug 0x364F (Dimmen nach § 14a EnWG), max. Einspeisung 0x3650 und Einspeisebegrenzung 0x365A–0x365C (§ 9 EEG bzw. Netzanschlussvertrag). Sie bleiben einstellbar, der Wert muss aber der Vereinbarung mit dem Netzbetreiber entsprechen. Ändert eine Person den Wert, erscheint zuerst eine Warnung; geschrieben wird erst, wenn derselbe Wert innerhalb von 2 min noch einmal gesetzt wird. Jede Änderung steht im Protokoll und als Benachrichtigung.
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
| Restfehler-Analyse | Solarprognose | 30 Tage | Hinweise je Gruppe ab 30 Werten |
| Gelernte Korrektur | Solarprognose | 60 Tage (mit je mindestens 8 Viertelstunden) | ab 60 Tagen, nur bei mindestens 3 % weniger Fehler |
| Verschattungskarte | Solarprognose | alle Sonnenpositionen des Jahres (bei 51° N rund 160) | je Position ab 5 Werten |
| Alterung (Drift) | Solarprognose | 365 Tage | nach einem Jahr |
| Mehrbedarf (Kalender) | Tagesbilanz, Netzladen | 24 Stunden in Mehrbedarfs-Terminen | sofort (Startwert 1,3) |

Ein Wert entspricht einer Viertelstunde mit Tageslicht; im Winter kommen etwa 25–35 am Tag zusammen, im Sommer mehr. Bei der Spitzenleistung zählen nur Viertelstunden mit ≥ 150 W/m² Einstrahlung, im Winter deutlich weniger.

---

## 7. Karten und Dashboard

**Dashboard „PV-Anlage“.** Die Integration legt es beim ersten Start selbst an und trägt es in die Seitenleiste ein. Dafür gibt es zwei Optionen unter *Konfigurieren*:
- **Dashboard „PV-Anlage“ automatisch in der Seitenleiste anlegen** (an): aus nimmt es aus der Seitenleiste; das Layout bleibt gespeichert.
- **Dieses Dashboard nur Administratoren zeigen** (aus). Bei mehreren Anlagen gilt es, sobald es bei einer an ist.

**Tab „Protokoll“.** Ganz rechts im Dashboard „PV-Anlage“ steht das Aktivitätsprotokoll mit den drei Detailstufen (siehe 4.6). Die Übersicht zeigt dafür keine Ereignisliste mehr.

**Dashboard „Wanddisplay“** (`/saj-wall`). Für kleine Wanddisplays wie das Shelly Wall Display: fünf Seiten (Jetzt, Speicher, Netzladen, Prognose, Steuern), jede genau ein Bildschirm, große Zahlen und Tasten, kein Scrollen; die Leiste unten wechselt die Seiten. Die Integration legt es wie das Dashboard „PV-Anlage“ an.

**Dashboard „Experte“** (`/saj-expert`). Nur für Administratoren und nur bei eingeschaltetem Expertenmodus. Die Karte zeigt alle Geräteeinstellungen mit Register, aktuellem Wert und Beschreibung. Erst nach Eingabe des Expertenpassworts lassen sie sich ändern; nach 15 min oder mit **Sperren** ist wieder Schluss. Ohne Karte gehen die Aktionen `ampere_modbus.unlock_expert` und `ampere_modbus.lock_expert` (nur Administratoren). Darunter steht der Abschnitt **„Nur Anzeige – Batteriegrenzen und Inselbetrieb“** mit den Werten aus 5.3; sie sind schon vor dem Entsperren sichtbar und lassen sich dort nicht ändern.

**Lesbarkeit.** Alle Karten nutzen eine Schriftskala nach den Textstilen von Apple: Fließtext 16 px, Nebentexte 15 px, Achsen, Legenden und Hinweise 13 px (nichts kleiner), Titel 20 px, Kennzahlen 22 px. Beschriftungen in Diagrammen haben einen Rand in Kartenfarbe, damit keine Linie durch Text läuft. Das Hausbild nutzt fast die ganze Breite und hat größere Schrift.

Änderst du das Dashboard selbst (Karten verschieben, Reiter ergänzen), bleibt es so, auch nach Updates. Solange du nichts änderst, übernimmt es bei einem Update das neue Layout. Die Aktion **Dashboard neu aufbauen** (`ampere_modbus.rebuild_dashboard`, nur Administratoren) setzt es bewusst auf das Layout der installierten Version zurück. Es erscheint nicht in der Liste unter Einstellungen → Dashboards, weil die Integration es selbst verwaltet. Hast du das Dashboard früher von Hand eingefügt, kannst du das alte löschen oder die Option ausschalten.

| Karte | Inhalt |
|---|---|
| `saj-house-card` | Gesamtsystem als Schaubild: Haus mit PV, Speicher, Zähler und Home Assistant, Live-Werte, Energielinien bewegen sich in Flussrichtung, Speicher-Füllstand, helle PV-Felder je nach Leistung, Statusringe an Wechselrichter und Speicher, Zustand Netz (netzgekoppelt/Inselbetrieb) und Internet, Sonne und Mond (mit Phase) laufen über den Himmel, Tippen öffnet die Details |
| `saj-overview-card` | was der Speicher jetzt tut und warum, Leistungen über die Zeit, Summen, Ereignisse |
| `saj-grid-charge-card` | Preise, Schwellen, Plan (blau = Laden nach Preis, orange = Laden für die Reserve, türkis = Halten), Ladezustandsprognose, Backup-Reserve mit Schalter und Rückmeldung, Lernstand |
| `saj-shift-card` | Tagesentscheidung, Bremse, Freigabe, Verlauf, Lernstand |
| `saj-solar-card` | Metaprognose, Quellen mit Ampel, Prognose gegen Messung, Genauigkeit, Anlage, Lernstand |
| `saj-wall-card` | eine Seite des Wanddisplays (Option `page`: jetzt, speicher, netzladen, prognose, steuern) |
| `saj-expert-card` | Geräteeinstellungen hinter dem Expertenpasswort (Entsperren, Werte schreiben, Sperren) |
| `saj-balance-card` | Tagesbilanzen, Nachtbedarf, Überschuss, Tagestyp, Lernstand, Schattenbilanz des Speichers |
| `saj-battery-card` | Batteriezustand, SOH, Temperatur, Zyklen |
| `saj-clock-card` | Uhrzeit und Abweichung des Wechselrichters |

Jede Karte findet ihren Sensor selbst und folgt der Sprache deines Profils. Der **?**-Knopf oben rechts öffnet dieses Handbuch an der passenden Stelle.

---

## 8. Sicherheit und Parallelbetrieb

- **Speicher nie ins Netz:** Die Integration enthält keine Einstellungen für eine Entladung ins Netz (siehe 4.9). Die Schattenbilanz prüft laufend, dass der Speicher nicht einspeist.
- **Expertenpasswort:** Geräteeinstellungen sind nur nach Eingabe des Passworts schreibbar, Vorgaben des Netzbetreibers (§ 14a EnWG, § 9 EEG) nur mit Bestätigung (siehe 5.3). Das Passwort wird nie im Klartext gespeichert, und es gibt keinen Weg daran vorbei – auch nicht für Administratoren oder Automationen.
- **Schreiben ist standardmäßig aus.** Vor dem Einschalten einer Steuerung das KiwiGrid-/EKD-HEMS abschalten, sonst überschreiben sich beide Systeme.
- **Nur Administratoren schreiben** (Option, Standard an): Register, Netzladen, Solarverschiebung, Reserve und `set_forecast` lehnen Änderungen von Nutzern ohne Admin-Rechte ab; Automationen und Skripte ohne Benutzer bleiben erlaubt. Jeder Schreibvorgang nennt den Nutzer im Log.
- **Keine Schreibstürme**: Nach einem Fehler warten Netzladen, Solarverschiebung und Reserve 5 min, danach doppelt so lange bis 2 h; eine Schutzregel-Verletzung wird erst nach einer Änderung neu versucht. Zusätzlich gilt ein Schreibbudget von höchstens 20 Schreibvorgängen je Register und Stunde und 150 am Tag. Das Zurückstellen (Ladefenster aus, ursprünglicher Modus und Ladeleistung) wird nie durch das Budget blockiert.
- **Neustart und Neuladen**: Stopp, Entladen und Neuladen warten auf einen laufenden Schritt und stellen dann zurück (Bremse, Ladefenster).
- **Antworten der Prognoseanbieter** werden auf Größe und Plausibilität geprüft; eine verspätete Modbus-Antwort wird nicht als Antwort auf die nächste Anfrage genommen.
- Die Integration erkennt fremde Änderungen beim Netzladen und schaltet die Steuerung ab; die manuelle Reserve schreibt höchstens alle 10 min neu. Die Solarverschiebung prüft 0x364D nur vor dem Bremsen (ist der Wert schon niedriger, bremst sie an dem Tag nicht).
- Beim Beenden von Home Assistant stellen Netzladen und Solarverschiebung zurück, was sie geändert haben; die manuelle Reserve behält ihren Wert absichtlich. Lade- und Haltefenster gelten nur für den heutigen Wochentag und enden im Wechselrichter zur geschriebenen Uhrzeit, auch wenn Home Assistant ausfällt. Maske und Betriebsart bleiben dann gesetzt; bleibt Home Assistant länger aus, gilt das Fenster am gleichen Wochentag der nächsten Woche wieder. Beim nächsten Start stellt die Integration zurück.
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
| Angehobene Reserve wird nicht geladen | Modus *Aus*, Schalter *Netzladen Reserve füllen* oder *Netzladen Steuerung* aus, Höchstpreis zu niedrig, weniger als 3 % fehlen, oder die Reserve stand schon vor dem Update so hoch (erst ein neues Anheben startet die Frist) |
| Speicher hält nie | nur im vorausschauenden Modus; gehalten wird nur bei einem Vorteil von mindestens 5 ct, also wenn später teurere Stunden kommen und der Speicher sonst nicht reicht |
| Mehrbedarf wirkt nicht | Kalender in den Optionen verknüpft? Wirkung nur im vorausschauenden Modus und nur in der Terminzeit (die 2 h entscheiden nur, ob der Tag aus dem normalen Profil herausbleibt) |

Ausführliche Logs: in `configuration.yaml` unter `logger:` `custom_components.ampere_modbus: debug`.

---

## 10. Ausblick

Geplant (siehe [dev_strategy.md](../../dev_strategy.md)):
- Automatische Backup-Reserve, die 0x3644 aus Dunkelflaute und Nachtbedarf selbst setzt.
- Restfehler-Analyse der Solarprognose mit Hinweisen auf systematische Fehler; ein neuronales Netz nach etwa 60 Tagen Daten (mit eigenem Lernstand).
- Eigene Börsenpreis-Prognose über die bekannten Tibber-Preise hinaus (bis etwa +48 h) aus Wind-, Solar- und Lastprognosen. So erkennt die Planung drohende teure Stunden früher.
- EEBUS-Schnittstelle zur Steuerbox: Die Integration empfängt Leistungsgrenzen des Netzbetreibers (Bezug nach § 14a EnWG, Einspeisung nach § 9 EEG) mit Heartbeat und Failsafe und begrenzt danach Netzladen und Einspeisung. Kopplung im Einrichtungsassistenten.
- Steuerbare Verbrauchseinrichtungen nach § 14a EnWG und Abrechnung gemischter Speicher (MiSpeL) als Ablösung des EKD-HEMS.
- Vollständige Unabhängigkeit vom ursprünglichen Code: die Verbindungsverwaltung neu schreiben, nach dem Laufzeittest von 3.0.0.
- Wanddisplay weiter verfeinern (Seiten, Bedienung am Shelly Wall Display).
- Weitere Sprachen: zuerst Niederländisch, danach Italienisch und Spanisch.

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
| Reserve füllen | Netzladen bis zur angehobenen Reserve, unabhängig vom Preis, bis zur Frist |
| Halten | Der Speicher entlädt nicht, das Haus läuft über das Netz (Ladefenster mit 1 % Leistung) |
| Mehrbedarf | Zeit mit erhöhtem Verbrauch (Feier, Vorbereitung), aus einem eigenen Kalender |

---

## 12. Anhang A – Feldtests (offene Tests)

Stand 29.12.2026, gilt ab Version 2.4.0b1. Diese Tests kann nur jemand an der echten Anlage machen. Sie zeigen, ob jedes Konzept auch am Wechselrichter so wirkt, wie es geplant ist. Simulator und Unit-Tests sind bestanden.

**So meldest du ein Ergebnis:** Test-ID, „bestanden“ oder „nicht bestanden“, die Uhrzeit und bei Abweichungen einen Screenshot der Karte oder des Aktivitätsprotokolls.

**Vorbereitung für alle Tests:**
- *Schreiben erlauben* ist an, *Netzladen Steuerung* ist an, das KiwiGrid-/EKD-HEMS ist aus.
- Im Dashboard sind die Netzladen-Karte und die Übersichtskarte offen.
- Die Register sieht man in der Parametrierung: *Ladefenster Freigabemaske* (0x3604), *Betriebsart* (0x3647), *Betrieb außerhalb der Zeitfenster* (0x365F), *Entladegrenze netzparallel* (0x3644), *Batterie-Ladeleistungsgrenze* (0x364D).

### 12.1 Übersicht

| ID | Test | Priorität | Stand |
|---|---|---|---|
| FT-01 | Betrieb nach dem Update auf 2.4.0b1 oder neuer | hoch | offen |
| FT-02 | Schreiben nur durch Administratoren | mittel | offen |
| FT-03 | Uhrzeit des Wechselrichters | niedrig | offen |
| FT-04 | Netzladen: Fenster setzen und zurückstellen | hoch | offen |
| FT-05 | Netzladen: Ende beim Ziel-Ladezustand | hoch | offen |
| FT-06 | Netzladen: Neustart von Home Assistant im Fenster | hoch | offen |
| FT-07 | Netzladen: anderes System überschreibt | mittel | offen |
| FT-08 | Vorausschauend: Vorhersage gegen Wirklichkeit | mittel | offen |
| FT-09 | Reserve von Hand schreiben und bestätigen | hoch | offen |
| FT-10 | Reserve füllen: Fenster finden und starten | hoch | teilweise bestanden (Fenster gefunden, 29.12.) |
| FT-11 | Reserve füllen: Stopp bei erreichter Reserve | hoch | offen |
| FT-12 | Reserve: keine Entladung darunter, Nachladen ab 3 % | hoch | offen |
| FT-13 | Reserve füllen: Frist und Höchstpreis | mittel | offen |
| FT-14 | Reserve füllen: Ausschalten beendet das Fenster | mittel | offen |
| FT-15 | Betriebsart und Backup-Reserve 0x3651 ablesen | mittel | offen |
| FT-16 | Halten: keine Entladung im 1-%-Fenster | hoch | offen |
| FT-17 | Halten: PV-Überschuss während des Haltens | mittel | offen |
| FT-18 | Halten: Ausschalten beendet das Fenster | mittel | offen |
| FT-19 | Solarverschiebung: Bezug der Prozentangabe 0x364D | hoch | offen |
| FT-20 | Solarverschiebung: Freigabe und Neustart | mittel | offen |
| FT-21 | Abwesenheit gilt nur für die Terminzeit | mittel | offen |
| FT-22 | Kalender Mehrbedarfe: Vorhersage und Lernen | mittel | offen |
| FT-23 | Lernstände nach Neustart | mittel | offen |
| FT-24 | Solarprognose: Quellen, Messung, Gewichte | mittel | offen |
| FT-25 | Inselbetrieb erkennen (nur mit sicherem Verfahren) | niedrig | offen |
| FT-26 | Gesamtsystem-Karte: Werte und Flussrichtung | mittel | offen |
| FT-27 | Dashboard „PV-Anlage“ wird automatisch angelegt | hoch | offen |

### 12.2 Grundlagen

**FT-01 Betrieb nach dem Update auf 2.4.0b1 oder neuer**
- Ziel: Das Update hat nichts verloren.
- Schritte:
  1. Update installieren und Home Assistant neu starten.
  2. Nach 5 min Karten, Protokoll und Log ansehen.
- Erwartet:
  - Alle Karten zeigen Werte, die Lernstände sind wie vorher, im Log steht kein Fehler von `ampere_modbus`.
  - Neu da sind die Schalter *Netzladen Reserve füllen* und *Netzladen Halten in Billigphasen* sowie die Zahlen *Netzladen Reserve erreichen in* und *Netzladen Höchstpreis Reserve*.
- Ablesen: Einstellungen → Geräte & Dienste → Gerät; Einstellungen → System → Protokolle.

**FT-02 Schreiben nur durch Administratoren**
- Ziel: Ein Nutzer ohne Admin-Rechte kann nichts in den Wechselrichter schreiben, Automationen schon.
- Voraussetzung: ein Testnutzer ohne Admin-Rechte; die Option *Schreiben nur durch Administratoren* ist an.
- Schritte:
  1. Mit dem Testnutzer anmelden und den Regler *Netzladen Ziel-Ladezustand* verstellen.
  2. Als Admin eine Automation anlegen, die denselben Wert setzt, und sie auslösen.
- Erwartet:
  - Schritt 1 wird mit „Nur Administratoren dürfen …“ abgelehnt, der Wert bleibt.
  - Schritt 2 wirkt.
- Ablesen: Meldung in der Oberfläche, Wert der Entität.

**FT-03 Uhrzeit des Wechselrichters**
- Ziel: Ladefenster nutzen die richtige Uhr.
- Schritte: Die Uhrzeit-Karte öffnen; bei mehr als 1 min Abweichung *Uhrzeit synchronisieren* drücken.
- Erwartet: Nach dem Synchronisieren liegt die Abweichung unter 10 s.
- Ablesen: Uhrzeit-Karte.

### 12.3 Netzladen

**FT-04 Netzladen: Fenster setzen und zurückstellen**
- Ziel: Ladefenster 7 wird richtig geschrieben und am Ende vollständig zurückgestellt.
- Voraussetzung: Modus *Preisgrenze*; die Grenze liegt knapp über dem nächsten günstigen Intervall. Die Werte von 0x3604, 0x3647 und 0x365F vorher notieren.
- Schritte: Den Beginn des geplanten Blocks abwarten, dann sein Ende.
- Erwartet:
  - Zu Beginn: Bit 6 in 0x3604 gesetzt, 0x3647 = 1 (Zeitsteuerung), 0x365F = 1, und die Batterie lädt mit der eingestellten Leistung (± 10 %).
  - Am Ende: Bit 6 gelöscht, 0x3647 und 0x365F wieder wie notiert.
  - Im Protokoll stehen „Netzladen gestartet“ und „beendet“ mit Grund.
- Ablesen: Parametrierung, Übersichtskarte (Batterieleistung), Aktivitätsprotokoll.

**FT-05 Netzladen: Ende beim Ziel-Ladezustand**
- Ziel: Das Fenster endet, sobald das Ziel erreicht ist, auch vor seinem geplanten Ende und auch im vorausschauenden Modus.
- Voraussetzung: Ziel-Ladezustand etwa 10 % über dem aktuellen Stand; der Block ist länger, als zum Laden nötig; *Netzladen PV-Anrechnung* auf 0 (sonst gilt ein niedrigeres Ziel).
- Schritte: Laden lassen, bis das Ziel erreicht ist. Einmal mit und einmal ohne *Netzladen vorausschauend*.
- Erwartet: Wenige Minuten nach dem Erreichen des Ziels endet das Fenster, und die Register sind zurückgestellt. Die Karte zeigt „Ziel erreicht“; im vorausschauenden Modus kann sie auch „Reicht“ oder „Hält“ zeigen, wenn danach ein Halten geplant ist.
- Ablesen: Netzladen-Karte, Aktivitätsprotokoll (Ende mit dem Plantext „Speicher hat das Ziel von … % erreicht …“).

**FT-06 Netzladen: Neustart von Home Assistant im Fenster**
- Ziel: Ein Neustart lässt keine Einstellung hängen.
- Schritte: Während ein Ladefenster läuft, Home Assistant neu starten.
- Erwartet:
  - Beim Stopp werden Bit 6, 0x3647 und 0x365F zurückgestellt.
  - Nach dem Start setzt die Planung das Fenster neu, wenn es noch gilt.
- Ablesen: Parametrierung gleich nach dem Neustart; das Protokoll zeigt das Ende mit „Home Assistant wird beendet“.

**FT-07 Netzladen: anderes System überschreibt**
- Ziel: Eingriffe von außen werden erkannt, und die Steuerung zieht sich zurück.
- Schritte: Während ein Fenster läuft, die Entität *Betriebsart* (0x3647) von Hand auf 0 stellen.
- Erwartet: Innerhalb einer Minute meldet die Karte „Ein anderes System hat … überschrieben“, und *Netzladen Steuerung* geht aus.
- Ablesen: Netzladen-Karte, Aktivitätsprotokoll.

**FT-08 Vorausschauend: Vorhersage gegen Wirklichkeit**
- Ziel: Die Ladezustandsprognose ist brauchbar.
- Schritte: Abends um 20 Uhr die vorhergesagte Kurve notieren (Screenshot), morgens um 7 Uhr den echten Ladezustand.
- Erwartet: Die Abweichung um 7 Uhr ist kleiner als 10 Prozentpunkte. Bei mehr bitte melden, mit dem Hinweis, ob der Abend ungewöhnlich war (Gäste, Sauna, E-Auto).
- Ablesen: Netzladen-Karte (Ladezustandsprognose), Übersichtskarte.

### 12.4 Reserve

**FT-09 Reserve von Hand schreiben und bestätigen**
- Ziel: 0x3644 wird geschrieben, und der Wechselrichter bestätigt den Wert.
- Schritte: *Backup-Reserve automatisch* aus, *Backup-Reserve manuell* auf einen neuen Wert stellen, kurz danach noch einmal ändern.
- Erwartet:
  - In der Rückmeldung steht nach höchstens 1 min ✓ mit Uhrzeit, und zwar für den zuletzt gewählten Wert.
  - Es erscheint keine Meldung „anderes System“.
- Ablesen: Netzladen-Karte, Abschnitt Rückmeldung des Wechselrichters.

**FT-10 Reserve füllen: Fenster finden und starten**
- Ziel: Nach dem Anheben der Reserve lädt der Speicher die fehlende Energie bis zur Frist, unabhängig vom Preis.
- Voraussetzung: Modus *Preisgrenze* oder *Automatisch*, *Netzladen Reserve füllen* an.
- Schritte: Die Reserve auf etwa 15 % über den aktuellen Ladezustand anheben und den Beginn des orangefarbenen Blocks abwarten.
- Erwartet:
  - Sofort: Die Karte zeigt „Reserve … %: … kWh fehlen, sie werden bis … Uhr … geladen“ und orangefarbene Intervalle.
  - Zu Beginn des Blocks: Ladefenster 7 aktiv, die Batterie lädt.
- Stand: Am 29.12. ist das Fenster gefunden worden. Offen ist noch der Start am Wechselrichter.
- Ablesen: Netzladen-Karte, Parametrierung, Übersichtskarte.

**FT-11 Reserve füllen: Stopp bei erreichter Reserve**
- Ziel: Das Reserve-Fenster endet, sobald die Reserve erreicht ist.
- Schritte: FT-10 weiterlaufen lassen, bis der Ladezustand die Reserve erreicht.
- Erwartet:
  - Innerhalb von 2 min endet das Fenster, auch wenn seine geplante Endzeit noch nicht erreicht ist.
  - Die Register sind zurückgestellt, im Protokoll steht „beendet“.
  - Ausnahme: Ein Intervall, das sich auch wegen des Preises lohnt, lädt weiter bis zum Ziel. Die Karte zeigt es dann blau.
- Ablesen: Netzladen-Karte, Aktivitätsprotokoll.

**FT-12 Reserve: keine Entladung darunter, Nachladen ab 3 %**
- Ziel: Unterhalb der Reserve entlädt der Speicher nicht, und es gibt kein ständiges Nachladen.
- Schritte: Nach FT-11 einen Abend und eine Nacht beobachten.
- Erwartet:
  - Der Ladezustand fällt nicht unter die Reserve. Erlaubt ist ein kleines Absinken durch Eigenverbrauch, höchstens etwa 1–2 %.
  - Ein neues Reserve-Fenster gibt es erst, wenn mindestens 3 % fehlen.
- Ablesen: Übersichtskarte (Ladezustand über 24 h), Aktivitätsprotokoll.

**FT-13 Reserve füllen: Frist und Höchstpreis**
- Ziel: Frist und Höchstpreis wirken.
- Schritte:
  1. *Netzladen Reserve erreichen in* auf 2 h stellen, dann die Reserve anheben.
  2. Danach *Netzladen Höchstpreis Reserve* unter den niedrigsten bekannten Preis stellen und die Reserve noch einmal anheben.
- Erwartet:
  - 1: Alle Blöcke beginnen innerhalb der nächsten 2 h (der letzte darf etwas darüber hinaus enden).
  - 2: Kein Block, und die Karte meldet „… kein Intervall unter dem Höchstpreis …“.
  - Danach beide Werte zurückstellen (12 h, 0).
- Ablesen: Netzladen-Karte.

**FT-14 Reserve füllen: Ausschalten beendet das Fenster**
- Ziel: Wer *Netzladen Reserve füllen* ausschaltet, beendet ein laufendes Reserve-Fenster.
- Schritte: Während ein orangefarbener Block läuft, den Schalter ausschalten.
- Erwartet: Innerhalb von 2 min ist das Fenster beendet, und die Register sind zurückgestellt.
- Ablesen: Netzladen-Karte, Aktivitätsprotokoll.

**FT-15 Betriebsart und Backup-Reserve 0x3651 ablesen**
- Ziel: Die Rückmeldung zeigt die echte Betriebsart. Damit klären wir, ob 0x4022 so arbeitet wie im Protokoll beschrieben.
- Voraussetzung: kein Lade- oder Haltefenster aktiv (sonst meldet das Netzladen „anderes System“).
- Schritte: Die Entität *Betriebsart* (0x3647) kurz auf *Backup* stellen und frühestens nach 12 min wieder zurück (der Hinweis braucht mehr als 6 min ohne Änderung, 0x4022 wird alle 5 min gelesen). Achtung: Im Backup-Modus lädt der Speicher sofort aus dem Netz.
- Erwartet:
  - Die Rückmeldung zeigt die Betriebsart Backup und den Wert von 0x3651.
  - Weicht die aktive Betriebsart von 0x3647 ab, erscheint ein Hinweis. Danach ist wieder alles wie vorher.
- Ablesen: Netzladen-Karte, Abschnitt Rückmeldung.

### 12.5 Halten in Billigphasen

**FT-16 Halten: keine Entladung im 1-%-Fenster**
- Ziel: Im Haltefenster (Ladefenster 7 mit 1 % Leistung) entlädt der SAJ nicht, und das Haus läuft über das Netz.
- Voraussetzung: Modus *Preisgrenze* oder *Automatisch*, *Netzladen vorausschauend* an, *Netzladen Halten in Billigphasen* an. Ein Tag, an dem Strom jetzt günstig und später deutlich teurer ist, und an dem der Speicher sonst vor den teuren Stunden leer würde.
- Schritte: Warten, bis die Karte „Hält die Ladung bis …“ zeigt, und 30 min beobachten.
- Erwartet:
  - Ladefenster 7 ist mit 1 % aktiv.
  - Die Batterieleistung liegt nahe 0; höchstens eine kleine Ladung um 1 % der Nennleistung ist erlaubt.
  - Der Hausverbrauch kommt aus dem Netz, der Ladezustand bleibt konstant.
- Ablesen: Übersichtskarte (Batterie- und Netzleistung), Parametrierung.

**FT-17 Halten: PV-Überschuss während des Haltens**
- Ziel: Klären, wohin PV-Überschuss im Haltefenster geht: in die Batterie oder ins Netz.
- Voraussetzung: wie FT-16, aber tagsüber mit Sonne. Das geht auch künstlich, mit einem kurzen Haltefenster per Hand über die Parametrierung: Fenster 7, 1 %.
- Erwartet: Das ist offen, die Planung rechnet vorsichtig mit „geht ins Netz“. Bitte melden: Batterieleistung, Einspeisung, PV-Leistung.
- Ablesen: Übersichtskarte.

**FT-18 Halten: Ausschalten beendet das Fenster**
- Ziel: Wer *Netzladen Halten in Billigphasen* oder *Netzladen vorausschauend* ausschaltet, beendet ein laufendes Haltefenster.
- Schritte: Während des Haltens einen der beiden Schalter ausschalten.
- Erwartet: Innerhalb von 2 min ist das Fenster beendet, und die Register sind zurückgestellt.
- Ablesen: Netzladen-Karte, Aktivitätsprotokoll.

### 12.6 Solarverschiebung

**FT-19 Solarverschiebung: Bezug der Prozentangabe 0x364D**
- Ziel: Klären, auf welche Nennleistung sich die Prozentangabe von 0x364D bezieht.
- Voraussetzung: ein sonniger Vormittag mit Tagestyp *Überschuss*, *Solarverschiebung Steuerung* an, Bremsleistung 1 kW.
- Schritte: Während die Bremse aktiv ist, die Batterieladeleistung 10 min lang ablesen.
- Erwartet: Die Ladeleistung liegt bei etwa 1 kW (± 0,2 kW). Wenn nicht, den Messwert und den Wert von 0x364D melden.
- Ablesen: Solarverschiebungs-Karte, Übersichtskarte.

**FT-20 Solarverschiebung: Freigabe und Neustart**
- Ziel: Freigabe, Zurückstellen und Neustart funktionieren.
- Schritte:
  1. Die Freigabe zur geplanten Zeit abwarten.
  2. An einem anderen Tag während der Bremse Home Assistant neu starten.
- Erwartet:
  - 1: Zur Freigabezeit steht 0x364D wieder auf dem gesicherten Wert.
  - 2: Beim Stopp wird 0x364D zurückgestellt; nach dem Start bremst die Verschiebung wieder, wenn es noch passt.
- Ablesen: Solarverschiebungs-Karte, Aktivitätsprotokoll.

### 12.7 Kalender und Lernen

**FT-21 Abwesenheit gilt nur für die Terminzeit**
- Ziel: Eine Abwesenheit ab morgen ändert die Vorhersage für heute nicht.
- Voraussetzung: Abwesenheitskalender verknüpft, *Netzladen vorausschauend* an, mindestens 2 Abwesenheitstage gelernt (sonst gibt es noch kein Abwesenheitsprofil, und die Kurve ändert sich nicht).
- Schritte: Einen Termin ab morgen 8 Uhr anlegen, nach 1 h die Ladezustandsprognose ansehen.
- Erwartet: Bis morgen 8 Uhr bleibt die Kurve unverändert; ab 8 Uhr fällt sie flacher.
- Ablesen: Netzladen-Karte (Ladezustandsprognose).

**FT-22 Kalender Mehrbedarfe: Vorhersage und Lernen**
- Ziel: Mehrbedarf wirkt in der Vorhersage und wird gelernt.
- Voraussetzung: Kalender „Mehrbedarf“ in den Optionen verknüpft.
- Schritte:
  1. Einen Termin für eine echte Feier oder Vorbereitung eintragen, mindestens 2 h.
  2. Vor dem Termin die Ladezustandsprognose ansehen.
  3. Am Tag danach den Lernstand prüfen.
- Erwartet:
  - 2: In der Terminzeit fällt die Kurve steiler, zu Beginn mit +30 %.
  - 3: Der Lernbalken *Mehrbedarf (Kalender)* zeigt die Stunden des Termins, und der Faktor (`extra_factor`) liegt plausibel zwischen 0,8 und 4.
- Ablesen: Netzladen-Karte, Tagesbilanz-Karte (Lernstand, zählt die Stunden aller Termine bis 24 h); den Faktor zeigt das Attribut `extra_factor` des Sensors *Tagesbilanz* (Entwicklerwerkzeuge → Zustände).

**FT-23 Lernstände nach Neustart**
- Ziel: Kein Lernstand geht verloren.
- Schritte: Alle Lernbalken notieren (Screenshot), Home Assistant neu starten, nach 5 min wieder vergleichen.
- Erwartet: Alle Balken sind mindestens so weit wie vorher.
- Ablesen: alle Karten mit Lernstand.

### 12.8 Solarprognose

**FT-24 Solarprognose: Quellen, Messung, Gewichte**
- Ziel: Die Quellen laufen, und die Metaprognose wird mit der Zeit besser.
- Schritte: Nach 3 Tagen und nach 14 Tagen jeweils einen Screenshot der Solarprognose-Karte machen.
- Erwartet:
  - Alle eingerichteten Quellen sind grün oder gelb.
  - Die Tagesprognose liegt an klaren Tagen höchstens 20 % neben der Messung.
  - Nach 14 Tagen haben die Quellen unterschiedliche Gewichte.
- Ablesen: Solarprognose-Karte.

### 12.9 Gesamtsystem-Karte

**FT-26 Gesamtsystem-Karte: Werte und Flussrichtung**
- Ziel: Die Karte zeigt die richtigen Werte, und die Energielinien laufen in die richtige Richtung.
- Voraussetzung: Karte `custom:saj-house-card` im Dashboard (Reiter Übersicht).
- Schritte: Zu drei Zeiten ansehen: tagsüber mit Sonne, abends beim Entladen und während einer Netzladung.
- Erwartet:
  - PV, Ladezustand, Batterie, Zähler und Hausverbrauch stimmen mit der Übersichtskarte überein.
  - Die Linien laufen von der PV zum Wechselrichter, beim Laden zur Batterie und beim Entladen von ihr weg.
  - Bei Einspeisung läuft die Netzlinie zum Strommast, bei Bezug zum Haus. Leitungen ohne Fluss sind blass.
  - Tippen auf ein Gerät öffnet seine Details.
  - Der Füllstand im Speichersymbol passt zum Ladezustand (grün, unter 30 % gelb, unter 15 % rot).
  - Der Anteil heller PV-Felder entspricht ungefähr PV-Leistung ÷ installierter Leistung (bei 8 kWp und 4 kW also etwa die Hälfte).
  - Der Ring am Wechselrichter ist im Netzbetrieb grün, im Inselbetrieb blau, bei Störung rot, sonst gelb; der Ring am Speicher folgt dem Batteriezustand.
  - Am Hausanschluss steht „netzgekoppelt“. Fehlen die Tibber-Preise, wird die Internetleitung rot und das Schild zeigt „Tibber: keine Preise“.
  - Die Sonne geht links auf, steht mittags oben und geht rechts unter, passend zu Sonnenauf- und -untergang am Standort. Der Mond steht, wenn er über dem Horizont ist, mit seiner aktuellen Phase am Himmel (zunehmend rechts beleuchtet). Nachts erscheinen Sterne.
- Ablesen: Gesamtsystem-Karte, Übersichtskarte, Mondkalender (z. B. Wetter-App).

**FT-27 Dashboard „PV-Anlage“ wird automatisch angelegt**
- Ziel: Das Dashboard kommt von selbst, und eigene Änderungen bleiben erhalten.
- Schritte:
  1. Update einspielen und Home Assistant neu starten.
  2. In der Seitenleiste „PV-Anlage“ öffnen.
  3. Eine Kleinigkeit ändern (z. B. eine Karte verschieben), speichern, Home Assistant neu starten.
  4. Optional: Unter *Konfigurieren* „Dieses Dashboard nur Administratoren zeigen“ einschalten und mit einem Benutzer ohne Admin-Rechte nachsehen.
- Erwartet:
  - „PV-Anlage“ steht in der Seitenleiste, mit fünf Reitern und der Gesamtsystem-Karte vorn.
  - Die Änderung aus Schritt 3 ist nach dem Neustart noch da.
  - Mit „nur Administratoren“ sieht ein normaler Benutzer das Dashboard nicht.
  - Die Aktion „Dashboard neu aufbauen“ (Entwicklerwerkzeuge → Aktionen) stellt das Auslieferungslayout wieder her.
- Ablesen: Seitenleiste, Protokoll (Einträge „Dashboard saj-pv …“).

### 12.10 Notstrom (optional)

**FT-25 Inselbetrieb erkennen**
- Ziel: Ein Netzausfall wird erkannt und protokolliert.
- **Sicherheit:** Nur mit einem sicheren Verfahren testen, zum Beispiel beim nächsten geplanten Netzausfall oder bei einem Test durch die Elektrofachkraft. Keine Eingriffe am Hausanschluss selbst vornehmen.
- Erwartet:
  - Im Protokoll steht „Stromausfall – Inselbetrieb“, danach „Netz wieder da“ mit Dauer.
  - Die Übersichtskarte hinterlegt die Zeit, und die verfügbare Notstromenergie passt zum Ladezustand.
  - In der Gesamtsystem-Karte steht am Hausanschluss „Inselbetrieb“, der Ring am Wechselrichter ist blau, und die Netzleitung ist grau („Netz getrennt“).
- Ablesen: Aktivitätsprotokoll, Übersichtskarte, Netzladen-Karte.

---

## 13. Anhang B – Variablen im Protokoll

Diese Liste erklärt jede Variable, die Stufe 3 des Protokolls als `Name = Wert` zeigt. In der Protokoll-Karte ist jeder Name ein Verweis auf seine Zeile hier; im Handbuch findest du ihn mit der Suche des Browsers. Die Tabellen in [2.2](#22-architektur-mit-ein--und-ausgangsgrößen) und [5.2](#52-entitäten-zum-bedienen) nennen in der Spalte *Im Protokoll*, welche Variablen zu einer Größe oder Einstellung gehören. Zahlen ohne Wert (leer) lässt das Protokoll weg.

<!-- log-variables:begin (generated by tools/build_docs.py from tools/log_variables.py) -->
| Variable | Einheit | Bedeutung | Ereignis |
|---|---|---|---|
| `actual` | % | Ist-Wert der Entladegrenze netzparallel 0x3644, vom Wechselrichter gelesen | Backup-Reserve geschrieben / abweichend |
| `avg_price` | ct/kWh | mittlerer Preis der geplanten Netzladung | Netzladen gestartet / angepasst / beendet |
| `basis` | – | Grundlage der Freigabe: live (laufender Test), backtest (Nachtest auf den gelernten Tagen) oder none | Preisprognose: Güte geändert |
| `below` | % | nächstniedrigere geprüfte Stufe (5-%-Raster) | Ziel-Ladezustand automatisch angepasst |
| `bt_days` | Tage | Tage im Nachtest | Preisprognose: Güte geändert |
| `by_user` | – | true = von einer Person geändert (bestätigt), false = von einer Automation oder der Integration | Netzbetreiber-Einstellung geändert |
| `capacity_kwh` | kWh | nutzbare Batteriekapazität in der Rechnung | Ziel-Ladezustand automatisch angepasst |
| `case` | – | Fall der Begründung: soc = Ladezustand (oder Entladegrenze + 5 %) schon am Höchstwert, covered = Bedarf gedeckt, partial = nur teilweise gedeckt, max = erst der Höchstwert deckt, cost = Kostenmaßstab | Ziel-Ladezustand automatisch angepasst |
| `caution` | 0,4–1,0 | gelernte Vorsicht (1,0 = wie eingestellt) | Ziel-Ladezustand automatisch angepasst |
| `cost_below_eur` | € | Kosten der nächstniedrigeren Stufe (Kostenmaßstab) | Ziel-Ladezustand automatisch angepasst |
| `cost_eur` | € | Kosten beim gewählten Ziel: Netzladen + spätere Netzenergie zu teuren Zeiten − Vergütung eingespeister PV | Ziel-Ladezustand automatisch angepasst |
| `cost_max_eur` | € | Kosten beim Höchstwert | Ziel-Ladezustand automatisch angepasst |
| `day` | Datum | beurteilter Tag | Vorsicht beim Netzladen angepasst; Solarverschiebung geplant / heute keine; Solarverschiebung gelernt |
| `day_type` | – | Tagesart: surplus = Überschuss, tight = knapp, deficit = Mangel, dark = Dunkelflaute, learning = lernt noch (< 3 Tage) | Solarverschiebung geplant / heute keine |
| `days` | Tage | Tage mit mindestens 8 gelernten Viertelstunden | Korrektur der Solarprognose aktiv / aus; Preisprognose: Güte geändert; Preisprognose / Netzladen: Einstellung geändert; Preisprognose: Nachtest |
| `empty_kwh` | kWh | Netzbezug, während die Batterie an ihrer Entladegrenze stand | Vorsicht beim Netzladen angepasst |
| `end` | Uhrzeit | Ende des geschriebenen Ladefensters | Netzladen gestartet / angepasst / beendet; Preisprognose angelernt; Börsenpreise von SMARD |
| `error` | – | Fehler des Abrufs: Schritt und Fehlerart (z. B. TimeoutError) | Preisprognose: Internetdaten fehlen / da; Börsenpreise von SMARD |
| `feedin_ct` | ct/kWh | eingestellte Einspeisevergütung | Ziel-Ladezustand automatisch angepasst |
| `frm` | % · 0,4–1,0 | Wert vorher: Ziel-Ladezustand (Ziel automatisch) bzw. Vorsicht (Vorsicht angepasst) | Ziel-Ladezustand automatisch angepasst; Vorsicht beim Netzladen angepasst; Preisprognose: andere Quelle |
| `full_time` | Uhrzeit | Uhrzeit, zu der die Batterie voll war (leer = nicht voll geworden) | Solarverschiebung gelernt |
| `grid_kwh` | kWh | geplante Netzenergie (Netzladen, Ziel automatisch); bei der Vorsicht: nachts aus dem Netz in die Batterie geladen | Netzladen gestartet / angepasst / beendet; Ziel-Ladezustand automatisch angepasst; Vorsicht beim Netzladen angepasst; Ladeleistung geplant |
| `hours` | – | angelernte Stunden dieser Portion | Preisprognose angelernt |
| `how` | – | Auslöser: manual = Knopf, auto = von selbst (gespeicherte Tagesbilanz unbrauchbar, neu angelernt) | Lernstand zurückgesetzt / Tagesbilanz neu angelernt |
| `key` | – | geänderte Einstellung (Schalter) | Preisprognose / Netzladen: Einstellung geändert |
| `keys` | – | Register, die ein anderes System geändert hat | Anderes System hat übernommen |
| `kw` | kW | eingestellte Ladeleistung (Netzladen; beim Halten nicht die geschriebene Leistung) bzw. eingestellte Bremsleistung (Solarverschiebung) | Netzladen gestartet / angepasst / beendet; Laden gebremst / Bremse angepasst |
| `kw_max` | kW | Obergrenze der Ladeleistung (*Ladeleistung höchstens*) | Netzladen gestartet / angepasst / beendet; Preisprognose / Netzladen: Einstellung geändert; Ladeleistung geplant |
| `kw_min` | kW | Untergrenze beim Anpassen der Leistung (20 % der Nennleistung) | Netzladen gestartet / angepasst / beendet; Preisprognose / Netzladen: Einstellung geändert; Ladeleistung geplant |
| `level_hours` | h | bekannte Stunden hinter der Niveaukorrektur (ab 12 wirksam) | Preisprognose: Niveau angepasst |
| `level_offset_ct` | ct/kWh | Niveaukorrektur des Wettermodells: Median von echtem Preis minus Schätzung der bekannten Stunden (höchstens ±15 ct) | Preisprognose: Niveau angepasst |
| `mae_base_ct` | ct/kWh | mittlerer Fehler von „wie heute“ (Vergleich) | Preisprognose: Güte geändert; Preisprognose: Nachtest |
| `mae_ct` | ct/kWh | mittlerer Fehler der Schätzung | Preisprognose: Güte geändert; Preisprognose: Nachtest |
| `mae_nn_pct` | % | mittlerer absoluter Fehler der Prognose mit Korrektur, in % der Klarhimmel-Energie (gewichtet, letzte 60 Tage) | Korrektur der Solarprognose aktiv / aus |
| `mae_raw_pct` | % | dasselbe ohne Korrektur | Korrektur der Solarprognose aktiv / aus |
| `margin_pct` | % | wirksamer Verbrauchsaufschlag = eingestellter Aufschlag × Vorsicht | Ziel-Ladezustand automatisch angepasst |
| `max` | % | Höchstwert (Schieberegler Ziel-Ladezustand) | Ziel-Ladezustand automatisch angepasst |
| `minutes` | min | Dauer des Inselbetriebs | Stromausfall – Inselbetrieb / Netz wieder da |
| `mis_kwh` | kWh | Fehlladung des Tages = kleinerer Wert von grid_kwh und spill_kwh | Vorsicht beim Netzladen angepasst |
| `mode` | – | Netzladen: off / limit (Preisgrenze) / auto; Backup-Modus: App-Modus 0x3647 (ein: 2 = Backup; aus: vorheriger Modus 0/1/3) | Netzladen gestartet / angepasst / beendet; Backup-Modus ein / aus |
| `need_kwh` | kWh | fehlende Energie bis zum Ziel-Ladezustand | Netzladen gestartet / angepasst / beendet |
| `next_kw` | kW | geplante Leistung des nächsten Ladeblocks | Netzladen gestartet / angepasst / beendet |
| `offset_min` | min | gelernter Versatz der Freigabezeit | Solarverschiebung geplant / heute keine; Solarverschiebung gelernt |
| `ok` | ja/nein | Güte belegt (≥ 14 Tage und genauer als „wie heute“) | Preisprognose: Güte geändert; Preisprognose / Netzladen: Einstellung geändert; Preisprognose: Nachtest |
| `pct` | % | Netzladen: Leistung des Ladefensters in % der Nennleistung (Halten: 1 %); Solarverschiebung: Ladeleistungsgrenze 0x364D in % der Nennleistung | Netzladen gestartet / angepasst / beendet; Laden gebremst / Bremse angepasst; Volle Ladeleistung freigegeben; Ladeleistungsgrenze von außen geändert |
| `power_plan` | Liste | geplante Ladeblöcke mit Leistung: Beginn–Ende · kW · kWh aus dem Netz · mittlerer Preis in ct/kWh | Netzladen gestartet / angepasst / beendet; Ladeleistung geplant |
| `price` | ct/kWh | Strompreis jetzt | Netzladen gestartet / angepasst / beendet |
| `pv_kwh` | kWh | Solarprognose der nächsten 24 h (sonst PV-Sensor aus den Optionen), zur Information; die Suche selbst rechnet mit der PV-Reihe je Viertelstunde | Ziel-Ladezustand automatisch angepasst |
| `reason` | – | Netzladen beendet: plan, error, override, off, stop, unload, other; Freigabe: time, export, behind, grid, end, stop, unload, mode_off, control_off | Netzladen gestartet / angepasst / beendet; Volle Ladeleistung freigegeben; Preisprognose lernt neu an |
| `register` | – | Adresse des geänderten Registers (hexadezimal) | Netzbetreiber-Einstellung geändert |
| `release_at` | Zeitpunkt | geplante Freigabe der vollen Ladeleistung | Solarverschiebung geplant / heute keine; Laden gebremst / Bremse angepasst |
| `removed_checks` | Zahl | verworfene Vergleiche des alten Modells im laufenden Gütetest | Gütetest der Preisprognose beginnt neu |
| `result` | – | Ergebnis des Entsperrens: ok, wrong = falsches Passwort, blocked = zu viele Fehlversuche, no_password = kein Passwort gesetzt | Expertenmodus entsperrt / Entsperren fehlgeschlagen / gesperrt |
| `retry_at` | Uhrzeit | Uhrzeit des nächsten Versuchs | Preisprognose: Internetdaten fehlen / da |
| `rule` | – | Vorgabe des Netzbetreibers: 14a = § 14a EnWG (Netzbezug dimmen), eeg9 = § 9 EEG bzw. Netzanschlussvertrag (Einspeisung begrenzen) | Netzbetreiber-Einstellung geändert |
| `run_ms` | ms | Rechenzeit der Suche nach dem Ziel | Ziel-Ladezustand automatisch angepasst |
| `saved_pct` | % | ursprüngliche Ladeleistungsgrenze 0x364D, die nach der Bremse zurückgestellt wird | Laden gebremst / Bremse angepasst |
| `shaped` | ja/nein | Leistung angepasst: das Fenster lädt mit weniger als der Obergrenze | Netzladen gestartet / angepasst / beendet; Ladeleistung geplant |
| `shift` | ja/nein | heute verschieben (true) oder nicht (false) | Solarverschiebung geplant / heute keine |
| `short` | kWh | Netzenergie laut Vorhersage beim gewählten Ziel: zu teuren Zeiten sowie Hausverbrauch aus dem Netz während Lade- oder Haltefenstern | Ziel-Ladezustand automatisch angepasst |
| `short_below` | kWh | dasselbe bei der nächstniedrigeren Stufe | Ziel-Ladezustand automatisch angepasst |
| `short_max` | kWh | dasselbe beim Höchstwert | Ziel-Ladezustand automatisch angepasst |
| `soc` | % | Ladezustand der Batterie; beim Backup-Modus: Reserve im Backup-Modus 0x3651 | Netzladen gestartet / angepasst / beendet; Ziel-Ladezustand automatisch angepasst; Stromausfall – Inselbetrieb / Netz wieder da; Backup-Modus ein / aus |
| `source` | – | Stufe der Schätzung: model, profile, yesterday, none | Preisprognose: Internetdaten fehlen / da |
| `spill_kwh` | kWh | PV, die bei voller Batterie eingespeist wird (Ziel automatisch: laut Vorhersage; Vorsicht: gemessen bei Ladezustand ≥ 98 %) | Ziel-Ladezustand automatisch angepasst; Vorsicht beim Netzladen angepasst |
| `spill_max_kwh` | kWh | dasselbe beim Höchstwert | Ziel-Ladezustand automatisch angepasst |
| `spot_source` | – | Quelle der Börsenpreise: energy-charts oder smard | Preisprognose angelernt; Börsenpreise von SMARD |
| `start` | Uhrzeit | Beginn des geschriebenen Ladefensters | Netzladen gestartet / angepasst / beendet; Preisprognose angelernt; Börsenpreise von SMARD |
| `surplus_kwh` | kWh | mittlerer Solarüberschuss der letzten 7 Tage zu Hause (ohne Tage mit Mehrbedarf) | Solarverschiebung geplant / heute keine |
| `target` | % | Soll-Wert der Entladegrenze netzparallel 0x3644 (Reserve von Hand) | Backup-Reserve geschrieben / abweichend |
| `target_soc` | % | wirksamer Ziel-Ladezustand (automatisch oder eingestellt) | Netzladen gestartet / angepasst / beendet |
| `tariff_a` | ct/kWh | gelernter Festanteil der Umrechnung Tarif = a + b × Börse | Preisprognose: Niveau angepasst |
| `tariff_b` | – | gelernter Faktor der Umrechnung (z. B. 1,19 mit Umsatzsteuer) | Preisprognose: Niveau angepasst |
| `tariff_pairs` | – | Stunden mit Börsen- und eigenem Tarifpreis (Umrechnung Börse → Tarif) | Preisprognose: Internetdaten fehlen / da; Preisprognose angelernt; Preisprognose: Niveau angepasst |
| `threshold` | ct/kWh | Preisschwelle „lohnt bis“ bzw. Preisgrenze | Netzladen gestartet / angepasst / beendet |
| `to` | % · 0,4–1,0 | Wert nachher (wie frm) | Ziel-Ladezustand automatisch angepasst; Vorsicht beim Netzladen angepasst; Preisprognose: andere Quelle |
| `trained_days` | Tage | Tage im Wettermodell (ab 14 nutzbar) | Preisprognose: Internetdaten fehlen / da; Preisprognose angelernt; Preisprognose: andere Quelle |
| `use_in_plan` | ja/nein | Schalter *Preisprognose im Plan nutzen* | Preisprognose: Güte geändert |
| `value` | – | geschriebener Wert in der Einheit der Entität | Netzbetreiber-Einstellung geändert; Preisprognose / Netzladen: Einstellung geändert |
| `veto` | ja/nein | der laufende Test (ab 3 Tagen) widerspricht dem Nachtest | Preisprognose: Güte geändert |
| `why` | – | Grund der Änderung: mis = Fehlladung, short = Batterie leer | Vorsicht beim Netzladen angepasst |
| `window` | – | Art des Fensters: price = Preis, reserve = Reserve füllen, hold = Halten | Netzladen gestartet / angepasst / beendet |
<!-- log-variables:end -->

---

## 14. Anhang C – Künstliche Intelligenz und EU AI Act

Stand 02.01.2027. Dieses Kapitel ist eine Selbsteinschätzung der Entwicklung und keine Rechtsberatung. Verbindlich sind die Verordnung selbst und am Ende die Rechtsprechung des Europäischen Gerichtshofs; die Leitlinien der Kommission sind eine Auslegungshilfe.

### 14.1 Ergebnis

- **Zwei Bausteine sind KI im Sinne der KI-Verordnung (EU) 2024/1689:**
  - die **gelernte Korrektur der Solarprognose**, ein kleines neuronales Netz,
  - das **Wettermodell der Preisprognose**, ein Nächste-Nachbarn-Verfahren, das aus 90 Tagen Wetter und Börsenpreisen lernt.
- **Alles andere ist regelbasierte Automatisierung oder einfache Statistik** und damit keine KI im Sinne der Verordnung. Dazu gehören der Netzladeplan, der automatische Ziel-Ladezustand, die gelernte Vorsicht, die Verbrauchs- und PV-Profile, die Gewichtung der Solarquellen und die Restfehler-Analyse.
- **Pflichten aus der KI-Verordnung entstehen für dieses Projekt praktisch keine:**
  - Die Integration steht unter einer freien Open-Source-Lizenz (MIT). Sie ist weder ein verbotenes Verfahren noch ein Hochrisiko-System, und es gibt keine Transparenzpflicht nach Artikel 50. Für solche Systeme gilt die Verordnung nicht (Artikel 2 Absatz 12).
  - Wer sie zu Hause privat nutzt, ist als natürliche Person in rein persönlicher, nicht beruflicher Tätigkeit von den Betreiberpflichten ausgenommen (Artikel 2 Absatz 10).
  - Hochrisiko ist sie nicht. Anhang III Nummer 2 erfasst KI-Systeme, die als **Sicherheitsbauteile** bei der Verwaltung und dem Betrieb kritischer digitaler Infrastruktur, des Straßenverkehrs oder der Wasser-, Gas-, Wärme- oder **Stromversorgung** eingesetzt werden sollen. Die Integration steuert nur einen privaten Heimspeicher hinter dem Netzanschluss und wirkt nicht beim Betrieb der Stromversorgung. Vor allem sind die KI-Bausteine keine Sicherheitsbauteile im Sinne von Artikel 3 Nummer 14 (Erwägungsgrund 55): Sie verändern nur Prognosen, die Schutzgrenzen sind feste Regeln.
- **Freiwillig gilt trotzdem:** Beide KI-Bausteine lassen sich abschalten, zeigen ihren Lernstand und wirken nur, wenn sie nachweislich besser sind als eine einfache Vergleichsregel. Jede Entscheidung steht mit Begründung im Protokoll.

### 14.2 Prinzip und Regeln

**Was ist ein KI-System?** Artikel 3 Nummer 1 definiert den Begriff; die Leitlinien der Kommission zerlegen die Definition in sieben Merkmale. Ein KI-System ist
1. maschinengestützt,
2. für einen in unterschiedlichem Grade autonomen Betrieb ausgelegt,
3. kann nach seiner Betriebsaufnahme anpassungsfähig sein,
4. auf ausdrückliche oder implizite Ziele ausgerichtet;
5. es leitet aus den Eingaben ab, wie es Ausgaben erzeugt,
6. etwa Vorhersagen, Inhalte, Empfehlungen oder Entscheidungen,
7. die physische oder virtuelle Umgebungen beeinflussen können.

Entscheidend ist Merkmal 5, das **Ableiten** („inference“). Es unterscheidet KI von herkömmlicher Software, die vorgegebenen Regeln folgt. Techniken, die ableiten, sind laut Erwägungsgrund 12 und den Leitlinien der Kommission vor allem **maschinelles Lernen** (aus Daten lernen, z. B. überwachtes Lernen und neuronale Netze) sowie logik- und wissensbasierte Verfahren.

**Was ausdrücklich nicht darunter fällt** (Leitlinien der Kommission C(2025) 5053, Randnummern 41–51):
- **Systeme zur Verbesserung mathematischer Optimierung** oder zur Beschleunigung seit Langem etablierter Verfahren wie linearer oder logistischer Regression (Rn. 42–45);
- **einfache Datenverarbeitung** nach festen Anweisungen, auch Sortieren, Filtern, Mittelwerte sowie beschreibende Auswertung und Darstellung (Rn. 46–47);
- **klassische Heuristiken**, also Regeln, Erfahrungswerte oder Suchverfahren ohne Lernen aus Daten (Rn. 48);
- **einfache Vorhersagen**, deren Leistung schon mit einer einfachen statistischen Lernregel erreichbar ist – auch wenn technisch maschinelles Lernen verwendet wird –, etwa „Mittelwert der Vergangenheit“ oder „wie letzte Woche“ (Rn. 49–51).

**Wann gilt die Verordnung nicht, obwohl KI drin ist?**
- **Artikel 2 Absatz 12:** nicht für KI-Systeme unter freien Open-Source-Lizenzen, außer sie werden als Hochrisiko-System, als verbotenes Verfahren (Artikel 5) oder als KI-System, das unter Artikel 50 fällt, in Verkehr gebracht oder in Betrieb genommen. Die Ausnahme entfällt, wenn die Software gegen Entgelt angeboten oder anders monetarisiert wird, etwa durch bezahlten Support; die Veröffentlichung auf GitHub allein ist keine Monetarisierung (Erwägungsgrund 103).
- **Artikel 2 Absatz 10:** nicht für die Pflichten von Betreibern, die natürliche Personen sind und KI im Rahmen einer rein persönlichen, nicht beruflichen Tätigkeit nutzen.

**Zeitplan** (mit den Änderungen durch die Verordnung (EU) 2026/1744, „Digital Omnibus on AI“, in Kraft seit 27.07.2026):
- seit 02.02.2025: Begriffsbestimmung, Verbote (Artikel 5) und KI-Kompetenz (Artikel 4). Seit 27.07.2026 verlangt Artikel 4 von Anbietern und Betreibern Maßnahmen zur Förderung der KI-Kompetenz ihres Personals, aber keinen bestimmten Kenntnisstand einzelner Personen.
- seit 02.08.2026: Transparenzpflichten (Artikel 50); für die maschinenlesbare Kennzeichnung (Artikel 50 Absatz 2) bei generativen Systemen, die vor dem 02.08.2026 in Verkehr gebracht wurden, Übergangsfrist bis 02.12.2026;
- ab 02.12.2027: Pflichten für Hochrisiko-Systeme nach Anhang III;
- ab 02.08.2028: Pflichten für Hochrisiko-KI in Produkten nach Anhang I.

**Regeln, die sich das Projekt selbst gibt** (für beide KI-Bausteine):
1. Die KI verändert nur **Prognosen**, nie direkt einen Schreibvorgang am Wechselrichter. Zwischen Prognose und Register stehen immer die festen Schutzregeln: keine Entladung ins Netz, Mindestfüllstand, § 14a EnWG und § 9 EEG, Grenzen des Herstellers.
2. **Nur mit Nachweis:** Ein KI-Baustein wirkt erst, wenn er in eigenen Daten besser ist als eine einfache Vergleichsregel. Fällt er zurück, wirkt er nicht mehr.
3. **Abschaltbar** über einen eigenen Schalter, ohne dass die übrigen Funktionen leiden.
4. **Nachvollziehbar:** Lernstand in der Karte; Einschalten, Abschalten und Güte mit Begründung im Protokoll.
5. **Begrenzt:** Korrekturen haben feste Obergrenzen.
6. **Eigene Umsetzung** ohne Fremdbibliotheken und ohne Cloud-KI. Gelernt wird nur aus den eigenen Messwerten und aus frei verfügbaren Wetter- und Börsendaten, ohne personenbezogene Daten Dritter.

### 14.3 Details je Baustein

| Baustein | Verfahren | KI im Sinne der Verordnung? | Begründung | Wirkung und Schutz |
|---|---|---|---|---|
| Gelernte Korrektur der Solarprognose (4.5) | neuronales Netz 8-8-1, überwachtes Lernen aus Viertelstunden | **ja** | maschinelles Lernen aus Daten, leitet die Korrektur selbst ab (Merkmal 5) | nur Prognose; erst ab 60 Tagen und nur bei ≥ 3 % weniger Fehler; auf ±30 % der Klarhimmel-Energie begrenzt; Schalter *Gelernte Korrektur der Prognose* |
| Wettermodell der Preisprognose (4.1) | k-nächste Nachbarn (K = 25) über Wind, Sonne, Temperatur, Tagtyp, Stunde, Brückentag; 90 Tage | **ja** (vorsichtige Einordnung) | überwachtes, fallbasiertes Lernen aus Daten, ohne feste Formel; das Verfahren wird in den Leitlinien nicht genannt. Es liegt nur solange außerhalb der einfachen Vorhersagen (Rn. 49–51), wie es besser ist als „morgen wie heute“ – genau das ist Bedingung für seine Nutzung | nur Prognose; im Plan nur mit Schalter *Preisprognose im Plan nutzen* und belegter Güte; vorsichtiger Wert P10; geladen wird nur bei bekanntem Preis |
| Niveaukorrektur und Tarifumrechnung (Teil der Preisprognose) | Median der Abweichungen; lineare Beziehung Tarif = a + b · Börse | nein (für sich) | einfache Statistik und lineare Regression (Rn. 42, 46) | begrenzt auf ±15 ct; wirkt nur auf das Wettermodell |
| Ersatzstufen der Preisprognose | eigene Preise der letzten 28 Tage; „morgen wie heute“ | nein | einfache Vorhersage (Rn. 49–51) | Band mindestens ±8 % |
| Gewichtung der Solarquellen, wirksame Leistung, Verschattungskarte, Drift | gleitende Fehler, Faktoren, Mittelwerte | nein | einfache Statistik (Rn. 46, 49–51) | nur Prognose |
| Restfehler-Analyse | Gruppen-Mittelwerte mit Standardfehler | nein | beschreibende Auswertung (Rn. 47) | nur Hinweise in der Karte |
| Tagestyp, Verbrauchs- und PV-Profil, Tagesverbrauch, Mehrbedarf, Freigabezeit | Mittelwerte und Verhältnisse je Stunde oder Tag | nein | einfache Vorhersage (Rn. 49–51) | Startwerte, Lernstand in der Karte |
| Gelernte Vorsicht beim Netzladen | feste Stufenregel: nach Fehlladung eine Stufe weniger, nach Engpass eine mehr (0,4–1,0) | nein | Regel ohne Lernen eines Modells (Rn. 48) | Schalter *Netzladen Vorsicht lernen*; Protokoll |
| Automatischer Ziel-Ladezustand | Suche über Planläufe: jede Stufe simulieren, die günstigste nehmen | nein | klassisches Suchverfahren über wenige feste Stufen nach einer vom Menschen vorgegebenen Kostenregel; kein Lernen, kein Schlussfolgern aus kodiertem Wissen (Erwägungsgrund 12; Rn. 46, 48) | Höchstwert bleibt die Grenze; Schalter |
| Netzladeplan, Leistung anpassen, Halten, Reserve, Solarverschiebung | feste Regeln und Simulation | nein | vorgegebene Anweisungen (Rn. 46, 48) | Schutzregeln, Schalter, Protokoll |

**Wenn jemand die Integration beruflich einsetzt** (z. B. ein Installateur für Kundenanlagen), gilt die Ausnahme für private Nutzung nicht. Die Einordnung als nicht hochriskant bleibt; hilfsweise regelt Artikel 6 Absatz 3, wann ein in Anhang III genanntes System trotzdem nicht hochriskant ist. Die Ausnahme für Open Source gilt auch für veränderte Fassungen, solange sie frei lizenziert, nicht monetarisiert und nicht hochriskant sind. Wer eine veränderte Fassung unter eigenem Namen vertreibt, muss die Einordnung selbst prüfen (zum Rollenwechsel bei Hochrisiko-Systemen: Artikel 25).

**Quellen:**
- Verordnung (EU) 2024/1689 (KI-Verordnung), Artikel 2, 3 (Nummern 1, 14, 62), 4, 5, 6, 25, 50, 113, Anhang III, Erwägungsgründe 12, 55, 103: https://eur-lex.europa.eu/eli/reg/2024/1689/oj
- Verordnung (EU) 2026/1744 (Digital Omnibus on AI), ABl. vom 24.07.2026, in Kraft seit 27.07.2026: https://eur-lex.europa.eu/eli/reg/2026/1744/oj
- Leitlinien der Kommission zur Begriffsbestimmung „KI-System“, C(2025) 5053 vom 29.07.2025: https://ai-act-service-desk.ec.europa.eu/
- Richtlinie (EU) 2022/2557 (Resilienz kritischer Einrichtungen), Artikel 2 Nummer 4 – auf sie verweist Artikel 3 Nummer 62 der KI-Verordnung für den Begriff „kritische Infrastruktur“
