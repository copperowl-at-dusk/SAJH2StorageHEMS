[English](user-guide.en.md) · [Deutsch](user-guide.de.md) · [简体中文](user-guide.zh-Hans.md) · **Nederlands**

# Handleiding SAJ H2 Storage HEMS

Versie 3.16.0. Deze handleiding beschrijft het hele systeem: wat het doet, hoe het beslist, wat elke instelling doet en welk gedrag je kunt verwachten. In Home Assistant open je ze via de knop **?** in elke kaart.

## Inhoud
1. [In één oogopslag](#1-in-één-oogopslag)
2. [Het hele systeem](#2-het-hele-systeem)
3. [Aan de slag](#3-aan-de-slag)
4. [Concept en regels per functie](#4-concept-en-regels-per-functie)
5. [Alle instellingen en hun effect](#5-alle-instellingen-en-hun-effect)
6. [Leervoortgang](#6-leervoortgang)
7. [Kaarten en dashboard](#7-kaarten-en-dashboard)
8. [Veiligheid en samenwerking met andere systemen](#8-veiligheid-en-samenwerking-met-andere-systemen)
9. [Problemen oplossen](#9-problemen-oplossen)
10. [Vooruitblik](#10-vooruitblik)
11. [Begrippen](#11-begrippen)
12. [Bijlage A – Veldtests](#12-bijlage-a--veldtests)
13. [Bijlage B – Variabelen in het activiteitenlogboek](#13-bijlage-b--variabelen-in-het-activiteitenlogboek)
14. [Bijlage C – Kunstmatige intelligentie en de EU AI Act](#14-bijlage-c--kunstmatige-intelligentie-en-de-eu-ai-act)

---

## 1. In één oogopslag

| Vraag | Antwoord |
|---|---|
| Wat is het? | Een lokale Home Assistant-integratie voor SAJ H2-hybride omvormers met de SAJ-hoogspanningsbatterij B2 en het SAJ-alles-in-één-systeem HS2. Ze werkt ook met het opslagsysteem Ampere.StoragePro (Ampere Storage Pro) in de uitvoering met een SAJ-omvormer; dat werd verkocht door Energiekonzepte Deutschland (EKD), dat zijn activiteiten heeft gestaakt nadat op 1 december 2026 een insolventieprocedure werd geopend. De oudere Ampere.Storage (SolarMax) past niet. De integratie praat rechtstreeks via Modbus TCP met de omvormer – geen cloud, geen bibliotheken van derden. |
| Wat leest ze? | Alle registers van het SAJ H2-protocol: PV, batterij, net, meters, instellingen (ongeveer 450 entiteiten, de meeste standaard uitgeschakeld). |
| Wat beslist ze? | **Laden uit het net** bij lage prijzen, **de reserve vullen** nadat die is verhoogd, de lading **vasthouden** in goedkope uren, **zonneverschuiving** naar de middagpiek, **back-upreserve** voor stroomstoringen. |
| Wat leert ze? | Dagbalans en verbruiksprofiel uit de langetermijnstatistieken, het extra verbruik van feesten en hun voorbereiding uit de agenda, de kwaliteit van elke bron van de zonneprognose, het effectieve piekvermogen van je PV-installatie, het beste moment voor de zonneverschuiving. |
| Wat schrijft ze? | Maar vijf dingen, en alleen als je het toestaat: laadvenster 7 (laden uit het net, reserve vullen en vasthouden), grens laadvermogen 0x364D (zonneverschuiving), ontlaadgrens net 0x3644 (handmatige reserve), de klok, en registers die je zelf wijzigt. |
| Standaard? | **Schrijven staat uit.** Elke sturing plant eerst en toont wat ze zou doen. |

**De kern in drie zinnen:** De integratie verzamelt prijzen, weersverwachtingen en het gemeten gedrag van je huis, leert daarvan en beslist wanneer de batterij wordt geladen, afgeremd of gespaard. Elke beslissing staat met haar reden in het activiteitenlogboek en in de kaarten. Schrijven moet uitdrukkelijk worden toegestaan; zonder dat zie je alleen het plan.

---

## 2. Het hele systeem

![Systeembeeld: huis met zonnepanelen, batterij en Home Assistant](../images/system-house.nl.svg)

Hoe alles samenhangt: de zonnepanelen op het dak leveren gelijkstroom (DC) aan de omvormer in de kelder. Die laadt en ontlaadt de batterij en voedt het huis via de meter en de netaansluiting; het overschot gaat naar het net. Home Assistant draait op een Raspberry Pi en communiceert via het thuisnetwerk (LAN) over Modbus TCP met de omvormer; prijzen en weersverwachtingen komen van internet.

### 2.1 Blokschema

![Blokschema](../images/diagram-blocks.nl.svg)

De **hub** is het enige deel dat met de omvormer praat. Hij leest cyclisch uit (standaard elke 15 s) en voert elke schrijfactie uit met bereikcontrole, beveiligingsregels en terugleescontrole. De functies (laden uit het net, zonneverschuiving, dagbalans, back-upreserve, zonneprognose, activiteitenlogboek) lezen zijn gegevens en geven hem schrijfopdrachten.

### 2.2 Architectuur met invoer en uitvoer

![Architectuur](../images/diagram-flow.nl.svg)

**Invoer**

| Bron | Grootheid | Eenheid, frequentie | gebruikt door |
|---|---|---|---|
| Omvormer (live) | laadniveau, vermogen van PV, batterij, net en huis, grenzen, klok | %, kW, elke 15 s | alle functies |
| Langetermijnstatistieken (recorder) | PV, huisverbruik, batterij laden/ontladen, afname, teruglevering per uur | kWh, per uur | dagbalans, verbruiksprofiel |
| Afwezigheidsagenda (optioneel) | afspraken | – | dagbalans, vooruitziend laden |
| Agenda extra verbruik (optioneel) | afspraken | – | dagbalans, vooruitziend laden |
| Tibber (optioneel) | prijs per interval (uur of kwartier) | ct/kWh, elke 15 min | laden uit het net |
| Open-Meteo, Forecast.Solar, Solcast (optioneel) | instraling op het paneelvlak of PV-vermogen, 48 u | W/m², kW, elke 30–105 min | zonneprognose |
| Open-Meteo satelliet | gemeten instraling | W/m², elke 30 min | installatiemodel van de zonneprognose |
| Extern model (optioneel) | `pv_kw`, kans op donkere windstilte | kW, 0…1, per 15 min | prognose-interface |

**Tussengrootheden**

| Grootheid | Betekenis | Gemaakt door | gebruikt door | In het logboek |
|---|---|---|---|---|
| Metaprognose P10 … P90 | PV-vermogen per 15 min met band | zonneprognose | prognose-interface, kaart | – |
| `pv_kw` (P50) | verwacht PV-vermogen | prognose-interface | laden uit het net (som over 24 u) | [`pv_kwh`](#v-pv_kwh) |
| P25 | voorzichtig PV-vermogen | zonneprognose | vooruitziend laden | – |
| Verbruiksprofiel per uur | gemiddeld huisverbruik en PV per uur van de dag | dagbalans | vooruitziend laden | – |
| Dagtype | overschot · krap · tekort · donkere windstilte | dagbalans | zonneverschuiving | [`day_type`](#v-day_type) |
| Nachtverbruik | verbruik van einde PV tot het volgende begin van PV | dagbalans | back-upreserve | – |
| Factor extra verbruik | hoeveel meer het huis verbruikt tijdens afspraken met extra verbruik | dagbalans | vooruitziend laden | – |
| Termijn reserve | tijdstip waarop een verhoogde reserve bereikt moet zijn | laden uit het net | laden uit het net | – |

**Uitvoer**

| Uitvoer | Register | Geschreven door | Voorwaarde | In het logboek |
|---|---|---|---|---|
| Laadvenster 7 (begin, einde, weekdag, vermogen), masker, app-modus, bedrijf buiten de vensters | 0x3604, 0x3647, 0x365F en venster 7 | laden uit het net (ook reserve vullen; vasthouden met 1 % vermogen) | *Schrijven toestaan* + schakelaar *Laden uit het net sturing* | [`start`](#v-start), [`end`](#v-end), [`pct`](#v-pct), [`window`](#v-window) |
| Grens laadvermogen batterij | 0x364D | zonneverschuiving | *Schrijven toestaan* + schakelaar *Zonneverschuiving sturing* | [`pct`](#v-pct), [`saved_pct`](#v-saved_pct) |
| Ontlaadgrens net | 0x3644 | back-upreserve (handmatig) | *Schrijven toestaan* + *Back-upreserve automatisch* uit | [`target`](#v-target), [`actual`](#v-actual) |
| Klok | tijdregisters | knop *Tijd omvormer gelijkzetten* | *Schrijven toestaan* | – |
| Sensoren, kaarten, activiteitenlogboek | – | alle | altijd | – |

---

## 3. Aan de slag

1. **Installeren** via de Marketplace (vroeger HACS): aangepaste repository `https://github.com/copperowl-at-dusk/SAJH2StorageHEMS` als *Integratie*, installeren, Home Assistant herstarten.
2. **Instellen**: Instellingen → Apparaten & diensten → *Integratie toevoegen* → SAJ H2 Storage HEMS. Vul het IP-adres in; poort 502 en unit-ID 2 kloppen meestal.
3. **Dashboard**: komt vanzelf. Na het instellen staat in de zijbalk **PV-installatie** (adres `/saj-pv`; het vroegere adres `/ampere-pv` en de oude kaarttypes `custom:ampere-…` blijven werken) met de tabbladen Overzicht · Instellingen · Zonneverschuiving · Zonneprognose · Onderhoud · Activiteitenlogboek, met de kaart van het hele systeem vooraan. Uitschakelen of alleen voor beheerders tonen: zie [hoofdstuk 7](#7-kaarten-en-dashboard). Met de hand gaat het nog steeds met [`dashboards/pv-anlage.yaml`](../../dashboards/pv-anlage.yaml) in de editor voor de ruwe configuratie van een leeg dashboard.
4. **Observeren**: laat het een paar dagen alleen plannen. De kaarten tonen wat er zou gebeuren en waarom.
5. **Agenda's** (optioneel): maak in Home Assistant twee lokale agenda's aan, bijv. “Afwezigheid” en “Extra verbruik”, en koppel ze onder *Configureren*.
6. **Inschakelen**: schakel eerst het KiwiGrid/EKD-HEMS uit, zet dan onder *Configureren* → *Verbinding, installatie en laden uit het net* **Schrijven toestaan** aan en schakel de gewenste sturing in.
7. **Zonneprognose** (optioneel): *Configureren* → *Zonneprognose* → inschakelen, helling en oriëntatie invullen, een bron kiezen. Solcast later in een eigen stap toevoegen.

---

## 4. Concept en regels per functie

### 4.1 Laden uit het net op basis van de prijs

**Doel:** stroom kopen en opslaan als die duidelijk goedkoper is dan later.

**Principe:**
1. De prijzen komen van de Tibber-actie `tibber.get_prices` (elke 15 min vernieuwd, plan elke minuut).
2. Elk interval krijgt een eigen drempel "loont tot": **75 %-kwantiel van de latere prijzen × rendement − minimaal prijsverschil**. In de modus *Prijsgrens* is de drempel je vaste grens (zonder minimaal prijsverschil). Telt de prijsschatting mee in het plan, dan horen de geschatte uren bij de latere prijzen: elk bekend interval heeft dan tot het einde een drempel, en de kaart zet de oranje lijn gestippeld voort over de geschatte uren (alleen weergave – geladen wordt nog steeds alleen bij een bekende prijs). Telt de schatting (nog) niet mee in het plan, dan blijft de doorgetrokken lijn de drempel waarop beslist wordt; die eindigt een uur voor het einde van de bekende prijzen, omdat er dan minder dan vier latere intervallen volgen. Vanaf daar loopt de lijn gestippeld verder – in het laatste uur van de bekende prijzen en over de geschatte uren – met de drempel die met de schatting zou gelden (*loont tot met schatting (telt niet in het plan)*); een verticale trede verbindt beide delen. Het bereik 10–90 % wordt bovenaan afgesneden als het meer dan 30 % boven alle andere waarden uitkomt (legenda: “bovenaan afgesneden”); tikken toont het exacte bereik. De legenda noemt alleen wat de grafiek toont, ook *nu* en het aangetikte uur.
3. Alleen de energie die ontbreekt tot het **doel-laadniveau** wordt gepland, in de goedkoopste intervallen onder hun drempel.
4. De zonneprognose verlaagt het doel (alleen bij laden tot het doel): doel − PV-som over 24 u × *zonneprognose meetellen* / capaciteit.
5. Met de sturing aan wordt het lopende blok in **laadvenster 7** geschreven, alleen voor de weekdag van vandaag. De vensters 1–6 blijven onaangeroerd. Daarna wordt alles hersteld.

**Vooruitziend laden** (schakelaar *Laden uit het net vooruitziend*): in plaats van het gat tot het doel voorspelt de planner het laadniveau in stappen van 15 minuten tot het einde van de bekende prijzen.
- Verbruik per uur uit het profiel (14 dagen thuis, afwezigheid apart) plus *verbruiksmarge*.
- PV per kwartier uit de voorzichtige P25 van de eigen zonneprognose, anders uit de prognose-interface (`pv_kw`), anders uit het PV-profiel van 7 dagen.
- De batterij ontlaadt tot de ontlaadgrens net (0x3644).
- Aangrenzende goedkope intervallen worden als blok beoordeeld. Er wordt alleen geladen als de later vermeden netenergie meer waard is dan de laadkosten plus het minimale prijsverschil per gekochte kWh.
- Zonder profiel (minder dan 3 volledige dagen) geldt weer laden tot het doel.
- Afwezigheid en extra verbruik uit de agenda's gelden per kwartier, alleen voor de tijd die een afspraak beslaat.

**Reserve vullen** (schakelaar *Laden uit het net reserve vullen*, modus *Prijsgrens* of *Automatisch*):
- Ligt de reserve (ontlaadgrens net 0x3644) boven het laadniveau, dan wordt de ontbrekende energie uit het net geladen, **ongeacht de prijs**.
- Vanaf het moment dat de reserve wordt verhoogd, heeft het plan *Reserve uit het net bereikt binnen* uur (standaard 12 u). In die tijd neemt het de goedkoopste bekende intervallen.
- *Laden uit het net maximumprijs reserve* (0 = geen grens) werkt als noodrem.
- Het laden voor de reserve stopt zodra de reserve bereikt is. Loont een interval ook vanwege de prijs, dan laadt het zoals gewoonlijk tot het doel.
- Eenmaal bereikt laadt het pas weer als er minstens 3 % ontbreekt. Bij de eerste start of na de update telt de bestaande reserve niet als verhoogd; pas een latere verhoging start de termijn.
- Onder de reserve ontlaadt de omvormer niet. De energie blijft voor een stroomstoring in de batterij tot de reserve wordt verlaagd.

**Vasthouden in goedkope uren** (schakelaar *Laden uit het net vasthouden in goedkope uren*, alleen vooruitziend):
- In goedkope intervallen kan de batterij haar lading houden; het huis draait dan op het net.
- Ze houdt alleen vast als de prognose toont dat de energie later duurdere netstroom vervangt (min het minimale prijsverschil per kWh). Houdt de batterij het ook zonder vasthouden vol, dan wordt er niet vastgehouden.
- Hoe: laadvenster 7 met 1 % vermogen. Het venster eindigt in de omvormer op de geschreven tijd, ook als Home Assistant uitvalt.
- PV-overschot tijdens een vasthoudinterval telt voor de zekerheid als niet opgeslagen.

**Vermogen aanpassen** (schakelaar *Laden uit het net vermogen aanpassen*, standaard: aan): *Laadvermogen net, maximaal* is de bovengrens. De planning bepaalt het vermogen per interval:
- Het goedkoopste interval van een laadblok laadt met vol vermogen (tot de grens, bijv. 10 kW).
- Intervallen met (bijna) dezelfde prijs (tot 0,5 ct/kWh verschil) delen de rest van de energie gelijk, afgerond op 0,5 kW. Het blok mag daarvoor groeien in aangrenzende intervallen met dezelfde prijs die ook lonen.
- Bij gelijke prijs komen latere intervallen eerst: de batterij staat zo korter vol.
- Nooit onder 20 % van het nominale vermogen (bij 10 kW: 2 kW), omdat de omvormer daaronder slechter werkt.
- Energie verschuift alleen binnen een blok; het laadniveau aan het einde van elk blok blijft zoals gepland.
- Waarom: lagere stroom betekent minder warmte en minder verlies. Voor de veroudering van LFP-batterijen telt vooral hoe lang ze vol en warm staan; het laadvermogen speelt tot ongeveer 0,5 C nauwelijks een rol.
- De omvormer krijgt een nieuw laadvenster als het vermogen verandert; kleine wijzigingen (onder 10 procentpunten van het nominale vermogen) worden niet geschreven. Uit = elk gepland interval met de grens zoals voorheen.
- In de kaart toont de rij *Vermogen aanpassen* het huidige vermogen; tikken in de prijsgrafiek toont het geplande vermogen per interval.
- Het logboek toont *Laadvermogen gepland* met elk laadblok: begin–einde · kW · kWh uit het net · gemiddelde prijs (niveau 2; niveau 3: variabele `power_plan`). Een nieuwe regel komt als de blokken veranderen; verandert alleen het vermogen, dan hoogstens elke 15 minuten. *Laden uit het net gestart / aangepast* bevat dezelfde lijst.

**Eigen prijsprognose** (sensor *Prijsprognose*, schakelaars *Prijsprognose via internet* en *Prijsprognose in het plan gebruiken*):
- Prijzen zijn alleen bekend tot het einde van de volgende dag (de prijzen voor morgen komen begin van de middag). Voor de uren daarna schat de integratie de prijzen zelf, tot 48 u vooruit: een voorzichtige waarde (10 %), een middelste en een hoge (90 %).
- Drie niveaus; het beste beschikbare geldt:
  1. **Weermodel:** beursprijs uit wind, zon, temperatuur, dagtype en uur (vergelijkbare uren van de laatste 90 dagen) en „brugdag of tussen de feestdagen” (24-12 – 1-1 en werkdagen tussen een feestdag en het weekend), omgerekend naar jouw tariefprijs met de geleerde relatie tarief ↔ beurs. De relatie wordt geleerd uit uren waarvoor de beursprijs en jouw tariefprijs bekend zijn; daarvoor worden de beursprijzen van gisteren tot morgen elke 3 u opgehaald. **Niveaucorrectie:** het model schat ook de laatste 36 bekende uren; de mediaan van de afwijking ten opzichte van je echte prijzen (vanaf 12 uur, hoogstens ±15 ct) wordt op de schatting daarna toegepast. De kaart toont die als „weermodel, niveau … ct”. Heeft internet en minstens 14 dagen leergegevens nodig.
  2. **Eigen prijzen:** jouw tariefprijzen van de laatste 28 dagen op hetzelfde uur en dagtype (werkdag, zaterdag, zon-/feestdag); recente dagen tellen zwaarder. Geen internet nodig.
  3. **Zoals vandaag:** de prijs van vandaag op hetzelfde uur.
- **Zonder internet** (of met de schakelaar uit) rekent ze verder met niveau 2 of 3. Na een fout probeert ze het na 1 u opnieuw.
- **In het plan** telt de schatting alleen als *Prijsprognose in het plan gebruiken* aan staat (standaard: uit) en de kwaliteit bewezen is: op minstens 14 dagen gecontroleerd en gemiddeld nauwkeuriger dan „morgen zoals vandaag”. Er wordt op twee manieren gecontroleerd: in de **lopende controle** (elke vooraf gemaakte schatting tegen de later bekende prijs) en in de **nabeoordeling** op de geleerde dagen (voor elk van de laatste 30 dagen gebruikt het model alleen gegevens die minstens twee dagen ouder zijn). De nabeoordeling geeft de schatting direct na het trainen vrij als ze beter is; vanaf 3 dagen lopende controle trekt een slechter resultaat daar de vrijgave weer in. De kaart toont onder de schakelaar de *kwaliteitscontrole* met beide resultaten, het logboek de items *Prijsprognose: nabeoordeling* en *kwaliteit gewijzigd*. De prognose waardeert dan de uren na de bekende prijzen met de voorzichtige waarde. Er wordt nog steeds alleen geladen in intervallen met een bekende prijs.
- De kaart toont de schatting gestreept met de band 10–90 %, daaronder bron, kwaliteit en of ze meetelt in het plan. Tik in de prijsgrafiek: boven de grafiek verschijnen de waarden van dat uur (bekende prijs, of schatting met spreiding). Elke schatting heeft een band van minstens ±8 % (minstens 1 ct/kWh). Onder de schakelaar *Prijsprognose in het plan gebruiken* staat de leerstand: gecontroleerde dagen van 14 met de verwachte datum, de afwijking tot nu toe vergeleken met „zoals vandaag” en, zodra bewezen, „klaar – inschakelen is nu zinvol”. Beide schakelaars staan in de kaart Laden uit het net onder *Vooruitziend laden* (alleen als vooruitziend laden aan staat) en op de apparaatpagina.
- Gegevensbronnen (alleen met internet): beursprijzen van Energy-Charts.info (Fraunhofer ISE), weer van Open-Meteo.com (CC BY 4.0). Is Energy-Charts niet bereikbaar, dan komen de beursprijzen van SMARD van de Bundesnetzagentur (CC BY 4.0, Bundesnetzagentur | SMARD.de). Energy-Charts geeft de licentie van de prijzen per biedzone mee; de kaart toont precies die tekst. Afhankelijk van de zone zijn de prijzen vrij te gebruiken (bijv. CC BY 4.0, Bundesnetzagentur | SMARD.de) of alleen voor privé- en intern gebruik – genoeg voor de sturing van je eigen huis. Er worden 10 vaste plaatsen in Duitsland opgevraagd; er worden geen gegevens van je huis verstuurd.

**Automatisch doel-laadniveau** (schakelaar *Laden uit het net doel automatisch*, alleen vooruitziend):
- De schuifregelaar *doel-laadniveau* wordt het **maximum**. Het plan zoekt in stappen van 5 % het laagste doel dat evenveel dure netstroom vermijdt als het maximum. Meer laden zou alleen netstroom kopen die de zon de volgende dag toch levert.
- De zoektocht loopt hoogstens elke 15 min of als prijzen, maximum, laadniveau of voorzichtigheid veranderen. De rekentijd staat in het attribuut `target_auto_ms` van de plansensor.
- Elke wijziging wordt gelogd met een **reden**, bijvoorbeeld: "Met dit doel houdt de batterij het volgens de prognose zonder dure netstroom vol tot de zon haar weer vult (zonneprognose 7,6 kWh) … Bij 65 % zou nog 1,4 kWh op dure tijden uit het net komen." Niveau 3 van het activiteitenlogboek toont alle getallen erachter.
- De laadniveauprognose van de kaart toont het automatische doel (gestreept), het maximum (gestippeld) en daartussen in beige de **gereserveerde ruimte voor zonnestroom**.

**Kostencriterium** (schuifregelaar *Laden uit het net terugleververgoeding*, 0 = uit): met een ingestelde terugleververgoeding neemt het automatische doel de **goedkoopste** van alle stappen: kosten van het laden uit het net + latere netenergie op dure tijden − vergoeding voor zonnestroom die bij een volle batterij wordt teruggeleverd. Zo laadt het plan 's nachts niet duur als die energie de volgende dag voor een paar cent zou moeten worden teruggeleverd. De reden noemt de kosten van het gekozen doel en zijn buren.

**Onnodige netlading en geleerde voorzichtigheid** (schakelaar *Laden uit het net voorzichtigheid leren*, standaard aan):
- **Onnodige netlading** per dag = de kleinste van "'s nachts uit het net in de batterij geladen" (12:00 de dag ervoor tot 12:00) en "overdag zonnestroom teruggeleverd omdat de batterij vol was" (laadniveau ≥ 98 %). De kaart toont de laatste dagen en de som over 14 dagen.
- **Tekort** per dag = netenergie terwijl de batterij op haar ontlaadgrens stond.
- Na elke dag past de integratie de **voorzichtigheid** aan: na een onnodige netlading (vanaf 0,5 kWh) zonder tekort één stap minder, na een tekort (vanaf 1 kWh) zonder onnodige netlading één stap meer. Voorzichtigheid 1,0 = zoals ingesteld; ze daalt hoogstens tot 0,4. Minder voorzichtigheid maakt de verbruiksmarge kleiner (marge × voorzichtigheid) en gebruikt een zonneprognose tussen P25 en P50 in plaats van de voorzichtige P25.
- Elke aanpassing wordt met haar reden gelogd. Uit = verbruiksmarge en zonneprognose zoals ingesteld.

**Verwacht gedrag:**
- 's Nachts of 's middags bij lage prijzen verschijnt een laadblok; de kaart toont prijs, drempel en voordeel.
- Houdt de batterij het volgens de prognose vol tot het einde van de bekende prijzen (alleen vooruitziend), dan wordt niets gepland ("Batterij houdt het vol").
- Overschrijft een ander systeem de waarden, dan schakelt de sturing zichzelf uit en meldt dat.
- Wijkt de klok van de omvormer meer dan 3 min af, dan wordt geen venster ingesteld.
- Na het verhogen van de reserve verschijnt een oranje blok “laden voor de reserve”; het eindigt zodra de reserve bereikt is.
- Tijdens het vasthouden toont de kaart blauwgroene intervallen en de status “Vasthouden”.

### 4.2 Zonneverschuiving

**Doel:** op zonnige dagen 's ochtends langzaam laden zodat de batterij de middagpiek opvangt. De terugleverpiek daalt, de batterij wordt toch vol.

**Regels:**
- Alleen verschuiven bij dagtype *overschot* (gemiddelde over 7 dagen) en overschot ≥ 1,5 × vrije batterijcapaciteit.
- Geplande vrijgave = midden van het geleerde PV-venster − 90 min + geleerde afwijking. Grenzen: begin PV + 1 u … min(laatste vrijgave, einde PV − 3 u).
- Vroege vrijgave als de teruglevering binnen 300 W van de terugleveringsgrens komt, als de batterij achterloopt of als laden uit het net loopt.
- Leren: meer dan 3 u voor het einde van PV vol → de volgende keer 30 min later. Niet vol → 60 min eerder. Grens ±180 min.

**Verwacht gedrag:** hoogstens twee schrijfacties per dag (rem aan, rem uit). Op sombere dagen gebeurt niets.

### 4.3 Dagbalans en afwezigheid

**Doel:** begrijpen hoeveel het huis 's nachts nodig heeft en hoeveel de zon overlaat.

**Regels:**
- Dag = uren met PV ≥ 0,05 kWh (geen tabellen voor zonsopgang nodig).
- Nachtverbruik = huisverbruik van einde PV tot het volgende begin van PV. Zonne-overschot = teruglevering + batterijlading in de PV-uren zonder laden uit het net.
- Dagtype uit gemiddelden over 7 dagen: overschot (≥ 1,5 × nachtverbruik), krap, tekort, donkere windstilte (overschot < 20 % van de nachtverbruik).
- Een dag is *afwezig* als een afspraak in de agenda minstens de helft van zijn nacht beslaat. Afwezige dagen worden apart geleerd.
- **Extra verbruik** (tweede agenda, bijv. feesten of hun voorbereiding): een afspraak van minstens 2 u markeert haar dag. Zulke dagen blijven buiten de normale gemiddelden en profielen.
- Hoeveel meer het huis in die tijden verbruikt, wordt uur per uur geleerd tegenover het normale profiel. Tot er genoeg gegevens zijn, is de startwaarde 1,3 (30 % meer); toegestaan bereik 0,8 tot 4.
- De prognose voor vooruitziend laden gebruikt deze factor tijdens de afspraken.

**Verwacht gedrag:** voorbije weken zijn meteen beschikbaar omdat de langetermijnstatistieken worden gelezen. Het dagtype verschijnt na 3 volledige dagen.

### 4.4 Back-upreserve

**Minimale lading (sinds 3.9.5):** in het expertdashboard stel je twee ondergrenzen in, beide 10–80 %: *Minimale lading aan het net* (0x3644) en *Minimale lading eilandbedrijf* (0x3645, ontlaadgrens bij stroomuitval). Beide worden in de omvormer geschreven zodra de expertmodus ontgrendeld is. De berekende en de handmatige reserve komen nooit onder de minimale lading aan het net en nooit onder 10 %; een lagere handmatige reserve wordt verhoogd. De reserve telt vanaf de minimale lading eilandbedrijf (beschikbaar bij stroomuitval = laadtoestand − eilandgrens). De netlaadkaart toont beide waarden. De regel net > eiland + 5 % blijft gelden.

**Doel:** genoeg energie bewaren voor een stroomstoring.

**Principe:** reserve (kWh) = (ontlaadgrens net 0x3644 − grens eilandbedrijf 0x3645) × capaciteit. Onder de ontlaadgrens net stopt de batterij met ontladen zolang het net er is; de rest staat klaar voor een stroomstoring.

**Automatisch (voorbeeld):** bereikt de kans op donkere windstilte de *drempel donkere windstilte*, dan toont de kaart de reserve voor 12 u van het geleerde nachtverbruik × 1,2. Er wordt nog niets geschreven.

**Handmatig:** schakel *Back-upreserve automatisch* uit, stel *Back-upreserve handmatig* in (5–95 %, de kaart toont de kWh). De integratie schrijft 0x3644 en controleert de beveiligingsregels (waarde > grens eilandbedrijf + 5 en < laadgrens − 5). Wijzigt een ander systeem de waarde, dan schrijft ze na 10 min opnieuw, met verdubbelende tussenpozen tot 6 u als die blijft veranderen.

**Reserve vullen:** ligt de nieuwe reserve boven het laadniveau, dan laadt de functie Laden uit het net de ontbrekende energie binnen de termijn (schakelaar *Laden uit het net reserve vullen*, zie 4.1). De omvormer zelf laadt niet onder 0x3644, behalve in de app-modus Back-up.

**Back-upmodus** (schakelaar *Back-upmodus*, schuifregelaar *Reserve in back-upmodus*): zet de app-modus 0x3647 op Back-up (waarde 2) en schrijft de reserve 0x3651 (minstens 10 %). Uit herstelt de vorige app-modus. Tijdens een laadvenster uit het net bewaart de integratie de opdracht en voert ze die na het venster uit. De kaart toont per grens met ✓, ⚠ of ✗ en de tijd of de omvormer de waarde heeft bevestigd.

**Verwacht gedrag:** terug op *automatisch* blijft de laatst geschreven waarde in de omvormer. Zonder *Schrijven toestaan* meldt de kaart "Schrijven staat uit".

**Terugmelding omvormer** (kaart Laden uit het net, onder de reserve): op het net of van het net (stroomstoring, uit de omvormertoestand 0x4004, elke 15 s), de actieve app-modus (0x4022, met een hint als die afwijkt van de ingestelde 0x3647), een balk met laadniveau, grens eilandbedrijf en reserve, en de energie die bij een stroomstoring beschikbaar is ((laadniveau − grens eilandbedrijf) × capaciteit). Daaronder doel en werkelijke waarde van 0x3644, 0x3645, 0x3646 en 0x3651 (elke 5 min gelezen, direct na elke schrijfactie teruggelezen): ✓ met tijd = geschreven en bevestigd, ✗ = de omvormer meldt een andere waarde (met reden), "gelezen" = geen doel. Verder de binaire sensor *Back-upreserve niet bevestigd* (probleem zolang doel ≠ werkelijk), de sensor *Beschikbare back-upenergie* en gebeurtenissen in het activiteitenlogboek (“Stroomstoring – eilandbedrijf”, “Net terug” met duur, reserve geschreven, reserve wijkt af); de overzichtskaart arceert het eilandbedrijf in haar grafiek.

### 4.5 Zonneprognose

**Doel:** de best mogelijke PV-prognose voor 48 u in stappen van 15 minuten, die zichzelf aanpast aan winter, zomer en je installatie.

**Principe:**
1. **Bronnen** (eigen aanvragen): Open-Meteo DWD ICON (instraling op het paneelvlak), Forecast.Solar openbaar (vandaag en morgen), Solcast hobby (optioneel, hoogstens 8 aanvragen per dag). Instraling van de satelliet dient als gemeten referentie.
2. **Fout per bron:** elke prognose wordt met haar vooruitblik (0–6 u, 6–24 u, 24–48 u) gearchiveerd en vergeleken met de gemeten PV. Fouten tellen relatief ten opzichte van de heldere-hemel-energie, zodat winter en zomer even zwaar wegen. Geheugen: halveringstijd 21 dagen.
3. **Metaprognose:** elke bron wordt gecorrigeerd met haar geleerde factor en gewogen met 1 / foutvariantie. De nauwkeurigste bron krijgt het grootste gewicht. Resultaat: P10 … P90.
4. **Installatiemodel:** een Kalmanfilter vergelijkt de gemeten PV met de instraling van de satelliet en schat het **effectieve piekvermogen** (paneelvermogen × systeemverliezen). Na een jaar volgt de trend (veroudering). Een schaduwkaart per zonnestand vangt de rest op. Sneeuw of storingen worden verworpen.
5. **Overdracht:** P50 naar de prognose-interface, P25 naar vooruitziend laden. Een externe `set_forecast` van de laatste 6 u wordt in de prognose-interface niet overschreven; vooruitziend laden gebruikt toch de eigen P25.

**Signaalstroom:** het prognosepad (oranje) bouwt de metaprognose elke 5 minuten opnieuw op uit de bronnen en geeft haar na nieuwe gegevens door, minstens elke 15 minuten. Het leerpad (groen) vergelijkt haar met de meting en past gewichten en installatiemodel aan.

![Zonneprognose: signaalstroom](../images/diagram-solar.nl.svg)

**Hoe de weging werkt:** elke bron wordt eerst gecorrigeerd voor haar bekende neiging tot over- of onderschatting (factor *a*). Daarna telt ze zwaarder naarmate haar recente fouten kleiner waren: gewicht = 1 / σ². Een bron met de helft van de fout krijgt vier keer het gewicht.

Rekenvoorbeeld voor één kwartier (heldere-hemel-vermogen 4 kW, verzonnen getallen):

| | Forecast.Solar | Open-Meteo |
|---|---|---|
| ruwe prognose | 2,0 kW | 2,4 kW |
| factor *a* (geleerd) | 0,90 | 1,05 |
| gecorrigeerd | 1,80 kW | 2,52 kW |
| fout σ (aandeel van het heldere-hemel-vermogen) | 15 % | 20 % |
| gewicht 1/σ² | 44 | 25 |
| aandeel | 64 % | 36 % |

- **P50** = (44 × 1,80 + 25 × 2,52) / 69 ≈ **2,06 kW**.
- **Band:** spreiding van de beste bron: 15 % × 4 kW = 0,6 kW. Met ±1,28 σ: **P10 ≈ 1,29 kW**, **P90 ≈ 2,83 kW**.

**Hoe *a* en σ² worden geleerd:** als een kwartier voorbij is, vergelijkt de integratie elke prognose met de gemeten energie. *a* is de factor waarmee de prognose gemiddeld het best bij de meting past (kleinste-kwadratenlijn door de oorsprong), begrensd tot 0,5–1,6. Een bron die altijd 10 % te hoog zit, komt uit op ongeveer 0,9. σ² is de spreiding van de fout die na de correctie met *a* overblijft.

**Regels erachter:**
1. **Eerlijk over de seizoenen:** alle fouten worden gedeeld door de heldere-hemel-energie van het kwartier. 0,2 kWh afwijking in december weegt even zwaar als 0,8 kWh in juni als beide 20 % zijn van wat mogelijk was.
2. **Recent, niet voor altijd:** oudere kwartieren verliezen gewicht. Na 21 dagen telt een kwartier nog maar half mee, na 42 dagen voor een kwart. Het vergeten loopt op de klok, nachten onderbreken het niet.
3. **Voorzichtige start:** een nieuwe bron begint met een aangenomen spreiding van 20 % en *a* = 1, geteld als 20 kwartieren. Eén toevalstreffer maakt haar geen favoriet.
4. **Gescheiden per vooruitblik:** elke bron heeft drie statistieken (0–6 u, 6–24 u, 24–48 u). Een bron kan voor vanmiddag vooroplopen en voor overmorgen nauwelijks meetellen.
5. **Band eerst bewust breed:** de bronnen gebruiken vergelijkbare weermodellen en zitten vaak samen fout. Daarom geldt eerst de spreiding van de beste bron. Vanaf 50 geëvalueerde kwartieren in dezelfde vooruitblikklasse geldt de gemeten spreiding van de metaprognose zelf, nooit smaller dan ongeveer 71 % (√0,5) van de beste bron. Naar boven is de band begrensd op 1,3 × het heldere-hemel-vermogen (maar nooit onder P50).
6. **Niet geleerd:** kwartieren met een zonnehoogte onder 5° of vrijwel geen mogelijke energie.

Technische beschrijving met formules en verwijzingen naar de code: [SOLAR_FORECAST.md](https://github.com/copperowl-at-dusk/SAJH2StorageHEMS/blob/main/custom_components/ampere_modbus/SOLAR_FORECAST.md) (Engels).

**Restfouten en geleerde correctie (sinds 3.9.0):**
- **Restfoutanalyse:** elk afgerond kwartier vergelijkt de prognose van de dag ervoor (P50, zonder correctie) met de gemeten PV. De afwijking in % van de heldere-hemel-energie wordt verzameld per tijd van de dag, zonnehoogte, maand, hemel (bewolkt, wisselend, helder) en temperatuur (geheugen 60 dagen). Zit een groep met minstens 30 waarden gemiddeld minstens 5 % ernaast en duidelijk buiten het toeval (meer dan twee standaardfouten), dan toont de kaart een **hint**, bijv. "12–13 uur: 8 % onderschat". Zo zie je systematische fouten, zoals schaduw op bepaalde tijden of een te hoog vermogen bij hitte.
- **Effectief vermogen:** de installatietegel toont het geleerde piekvermogen ook in % van het nominale vermogen. Een waarde die maandenlang duidelijk onder 100 % ligt, wijst op verliezen (vervuiling, defect, veroudering); de trend per jaar verschijnt na een jaar gegevens als drift.
- **Geleerde correctie:** een klein neuraal netwerk (8 invoerwaarden: prognose ten opzichte van de heldere hemel, zonnehoogte, zonnestand ten opzichte van de panelen, seizoen, tijd van de dag, temperatuur; 8 verborgen knopen) leert uit dezelfde kwartieren hoever de prognose ernaast zit. Het is zelf geschreven, zonder bibliotheken van derden.
- **Alleen als het aantoonbaar helpt:** het netwerk wordt voor elke leerstap getoetst (het kent het kwartier dan nog niet). De correctie wordt pas gebruikt na 60 dagen gegevens en alleen zolang ze de gemiddelde fout met minstens 3 % verlaagt. Ze verschuift de hele band en is begrensd tot ±30 % van de heldere-hemel-energie. Wordt ze actief of weer uitgeschakeld, dan staat dat met de reden in het activiteitenlogboek.
- **Uitschakelen:** *Configureren* → *Zonneprognose* → *Geleerde correctie van de prognose*. De restfoutanalyse loopt altijd.
- **Indeling:** het netwerk is een lerend model en daarmee het eerste AI-onderdeel in de zin van de EU AI Act; het verandert alleen de prognose, nooit rechtstreeks een schrijfactie. De indeling staat in [bijlage C](#14-bijlage-c--kunstmatige-intelligentie-en-de-eu-ai-act).

**Statuslampje per bron:** groen = actueel · geel = niet actueel, wordt nog gebruikt · rood = niet bereikbaar, niet gebruikt · grijs = uit. Alleen groene en gele bronnen worden gebruikt.

**Verwacht gedrag:** de prognose werkt zodra de eerste bron is ingesteld. In de eerste dagen zijn alle gewichten ongeveer gelijk; na verloop van tijd domineert de nauwkeurigste bron. De kaart toont de prognose van de dag ervoor (vooruitblik 6–24 u) als gestreepte lijn boven de gemeten PV, met de afwijking.

### 4.6 Activiteitenlogboek en overzicht

Elke beslissing wordt met haar reden gelogd (180 dagen, blijft bewaard na een herstart): laden uit het net gestart en gewijzigd (de plantekst noemt de oorzaak: prijs, reserve of vasthouden), beëindigd (met de reden: plan, fout, ander systeem, sturing uit, herstart); dagbeslissing, rem en vrijgave van de zonneverschuiving; leerstappen; overname door een ander systeem; problemen. De overzichtskaart toont PV, huis, batterij en net over 12/24/48 u met gearceerde laad- en remfasen. Met ◀ en ▶ of het datumveld kun je eerdere perioden bekijken; oudere dagen zonder gedetailleerde waarden verschijnen als uurwaarden uit de langetermijnstatistieken. Hetzelfde geldt voor het verloop van SOH/temperatuur in de batterijkaart en de geschiedenis van reserve en donkere windstilte in de kaart Laden uit het net. De zonnekaart doet dat dag voor dag voor de laatste 30 dagen, gemeten tegen de prognose van dat moment. Sinds 3.5.0 heeft het activiteitenlogboek een **eigen tabblad** ("Activiteitenlogboek", helemaal rechts) met drie **detailniveaus**: niveau 1 *Resultaten* (wat er gebeurde, met de kerngetallen), niveau 2 *Redenen* (plus de reden in woorden), niveau 3 *Toestandsgegevens* (plus elke variabele en elk tussenresultaat dat tot de beslissing leidde, als `naam = waarde`). Elke variabele wordt uitgelegd in [bijlage B](#13-bijlage-b--variabelen-in-het-activiteitenlogboek); in de kaart opent een tik op de naam meteen de uitleg. De browser onthoudt het gekozen niveau. Sinds 3.14.0 toont het tabblad perioden van 12 u tot 30 dagen en gaat met ◀ en het datumveld 180 dagen terug; oudere regels laadt de kaart zo nodig bij. Een **filter** toont alleen *Laden uit het net*, *Zon*, *Systeem* of *Waarschuwingen*; het **zoekveld** vindt woorden in titel, reden en variabelen (meerdere woorden: alle moeten voorkomen; Esc maakt het veld leeg). Zo blijft elke regel navolgbaar.

### 4.7 Klok en batterijgezondheid

- **Klok:** de omvormer kent alleen kloktijden; zijn klok is belangrijk voor de laadvensters. De klokkaart toont de afwijking en biedt *Tijd omvormer gelijkzetten*.
- **Batterijgezondheid:** OK / waarschuwing / storing uit de BMS-foutwoorden, plus laadniveau, gezondheid (SOH), temperatuur en berekende volledige cycli.

### 4.8 Prognose-interface voor eigen modellen

Een buitenste regelkring kan een PV-prognose en de kans op donkere windstilte aanleveren (reeks per 15 minuten, tot 2 dagen, 36 u geldig):

```yaml
action: ampere_modbus.set_forecast
data:
  start: "2026-12-28T00:00:00+01:00"
  step_minutes: 15
  pv_kw: [0, 0, 0.3, 1.2]
  dunkelflaute: [0.2, 0.2, 0.4, 0.7]
  source: "mijn model"
```

**Voorrang van de PV-prognose:** voor de som over 24 u (laden tot het doel): externe `set_forecast` (jonger dan 6 u) → eigen zonneprognose (P50) → veld *Sensor zonneprognose* → geen PV. Vooruitziend laden: eigen P25 → prognose-interface → PV-profiel van 7 dagen.

### 4.9 Schaduwbalans van de batterij (alleen ter informatie)

**Resultaat in één oogopslag:** de dagbalanskaart toont hoeveel net- en zonnestroom de batterij bevat en waar die heen gaat – vandaag, deze maand, dit jaar. De rij "batterij naar het net" moet 0 blijven; anders verschijnt een waarschuwing.

**Principe:** bij elke uitlezing van de omvormer (ongeveer elke 15 s) worden alleen gelijktijdige stromen aan elkaar toegerekend, in dezelfde volgorde als bij de Abgrenzungsoption van de MiSpeL-vaststelling, maar fijner dan haar kwartieren:
- afname uit het net wordt eerst toegerekend aan het laden van de batterij: *geladen uit het net* = min(afname, lading); de rest van de lading is *geladen met zonnestroom*.
- teruglevering wordt eerst toegerekend aan het ontladen: *batterij naar het net* = min(teruglevering, ontlading); de rest van de ontlading voedt het huis.
- De rest van de teruglevering is *zonnestroom teruggeleverd aan het net* = teruglevering − batterij naar het net.
- De inhoud van de batterij wordt in twee delen bijgehouden (net, zon). Bij ontladen wordt naar verhouding uit beide genomen (gemengde opslag); na elk kwartier worden beide geschaald naar de gemeten inhoud (laadniveau × capaciteit), zodat de verliezen naar verhouding worden verdeeld.
- Voorbeeld: batterij 's nachts vol geladen uit het net, 's middags zonne-overschot. De batterij laadt noch ontlaadt intussen, dus *batterij naar het net* blijft 0 – de teruglevering is alleen zonnestroom. De netstroom blijft in de batterij tot het huis hem verbruikt.
- Daarnaast de teruglevering van dit jaar ten opzichte van de forfaitaire grens van 500 kWh per kWp.

**Sensoren:** *Netaandeel in de batterij (schaduwbalans)* in % en zes tellers voor de langetermijnstatistieken: *Batterij geladen uit het net*, *Batterij geladen met zonnestroom*, *Huis gevoed met opgeslagen netstroom*, *Huis gevoed met opgeslagen zonnestroom*, *Zonnestroom teruggeleverd aan het net*, *Batterij teruggeleverd aan het net*.

**Start en bijwerken (sinds 3.9.1):** bij de eerste start wordt de balans één keer met terugwerkende kracht berekend uit de geschiedenis die Home Assistant voor de vermogens *Batterij* en *Net* van de integratie heeft opgeslagen (standaard 10 dagen, in het uitleesritme). Daarna bewegen kaart en tellers bij elke uitlezing; het lopende kwartier telt meteen mee. De herkomst van de batterij-inhoud aan het begin van de geschiedenis is onbekend – die telt als zonnestroom. Zonder geschiedenis (recorder uit of entiteiten uitgesloten) telt de balans vanaf de update.

**Tolerantie (sinds 3.9.4):** een omvormer die op nul netafname regelt, schiet bij lastsprongen kort door (bijv. als de waterkoker uitschakelt): een paar seconden gaat er wat batterijstroom naar het net. Gelijktijdige teruglevering en ontlading tot **0,1 kW per uitlezing** telt daarom als *waarvan binnen de tolerantie* en niet als *batterij naar het net*. De waarschuwing verschijnt pas als op een dag meer dan **0,1 kWh** en tegelijk meer dan **1 % van de ontlading** van de batterij naar het net gaat. Alle drie waarden zijn in de opties instelbaar; het zijn eigen keuzes, geen norm. De kaart toont ook hoe vaak en hoe lang die dag batterijstroom naar het net ging – korte losse gebeurtenissen wijzen op doorschieten, lange op een andere oorzaak. Na een wijziging van de dode band rekent de balans één keer opnieuw uit de geschiedenis.

**Juridisch kader (stand 31-12-2026, geen juridisch advies):** de MiSpeL-vaststelling van de Duitse Bundesnetzagentur (618-25-02 van 1-10-2026, van kracht sinds 21-10-2026) staat gemengd geladen batterijen toe met de Abgrenzungsoption of de Pauschaloption. Beide gelden alleen bij directe verkoop, niet bij een vaste terugleververgoeding; afrekenen kan alleen met geijkte, wettelijk conforme meters; tot 30-09-2027 moeten net- en meetbedrijf instemmen; de Pauschaloption start pas na goedkeuring van de staatssteun door de EU. De schaduwbalans vervangt geen van deze metingen – ze maakt de hoeveelheden zichtbaar.

**Batterij nooit naar het net:** de integratie bevat geen instellingen waarmee de batterij naar het net zou kunnen ontladen. Als app-modus schrijft ze alleen eigen verbruik, tijdmodus en back-up; meldt de omvormer een andere modus, dan start het laden uit het net niet.

---

### 4.10 Signaalanalyse (prognose tegenover werkelijk)

**Waarvoor:** de pagina *Signaalanalyse* in het dashboard toont per systeem hoe goed de prognoses zijn en hoe ze met het leren beter worden: zon, huisverbruik, stroomprijs, batterij en net, zonneverschuiving en balans.

**Wat wordt opgeslagen (signaalarchief):**
- per kwartier de **werkelijke waarde** (gemiddelde van de minuutwaarden): pv, huis, batterij (+ laden), net (+ afname), laadtoestand, tariefprijs, netaandeel in de batterij;
- de **prognose** zoals die **24 u, 6 u en 1 u vooraf** voor dit kwartier gold: pv (met bereik 10–90 % bij 24 u), huisverbruik, prijs (met bereik), laadtoestand, gepland laden uit het net;
- de **toestanden**: laden uit het net (wacht, gepland, laadt, houdt vast …), geleerde correctie, kwaliteit en gebruik van de prijsschatting, niveaucorrectie, automatisch doel, reserve, voorzichtigheid, zonneverschuiving, dagtype, afwezigheid.
- 180 dagen; daarna wordt de oudste dag gewist. Bij de eerste start vult de integratie de werkelijke waarden eenmalig aan uit de HA-statistiek (5-minutenwaarden van de laatste dagen, daarvoor per uur). Prognoses van vroeger bestaan niet: de vergelijking vult zich vanaf de update.

**Bediening:** periode 1, 3, 7 of 30 dagen; ◀ ▶, het datumveld of vegen over een grafiek verschuiven het venster tussen *nu − 180 dagen* en *nu + de langste prognosehorizon*; *Nu* springt terug. "Nu" is altijd een rode verticale lijn; rechts daarvan toont een brede, lichte lijn de huidige prognose. De voorsprongen 24 u, 6 u en 1 u zijn aan en uit te zetten (lange streepjes, korte streepjes, punten). Tikken toont de waarden van dat kwartier.

**Leergedrag aflezen:** onder elke grafiek staan per voorsprong de **gemiddelde fout** en de **afwijking** (prognose min werkelijk) in de zichtbare periode. Daalt de fout over de weken, dan leert het systeem; een afwijking wijst op een systematische fout (bijv. prijsniveau). De statusbalken eronder tonen wanneer welk onderdeel werkte, bijvoorbeeld vanaf wanneer de geleerde correctie actief is.

## 5. Alle instellingen en hun effect

### 5.1 Opties van de integratie (Configureren)

De opties openen als menu met drie delen; elk deel wordt apart opgeslagen.

**Verbinding, installatie en laden uit het net**

| Instelling | Effect | Standaard |
|---|---|---|
| Naam | apparaatnaam en voorvoegsel van de entiteitnamen | SAJ H2 |
| IP-adres, Modbus-TCP-poort, unit-ID | verbinding met de omvormer | –, 502, 2 |
| Uitleesinterval | seconden tussen twee uitlezingen; korter = sneller maar meer belasting | 15 s |
| Nominale batterijcapaciteit | gebruikt als de omvormer geen capaciteit meldt | 16 kWh |
| Nominaal vermogen omvormer | rekent de procentuele vermogensgrenzen om naar kW | 6 kW |
| Nominaal PV-vermogen | basis van de terugleveringsgrens van de zonneverschuiving en startwaarde van de zonneprognose | 8 kW |
| Alle registers lezen | uitgebreide registertabel, gespreid en veilig voor KiwiGrid | aan |
| **Schrijven toestaan** | bedrijfsregisters mogen worden geschreven; zonder dat wordt alles alleen gepland | **uit** |
| Expertmodus | apparaatinstellingen (batterij wekken, herstart, foutgeschiedenis wissen) beschrijfbaar – alleen na invoer van het expertwachtwoord in het dashboard "Expert" (15 min); bij het inschakelen stel je het wachtwoord in (minstens 8 tekens, alleen een hash wordt opgeslagen) Het wachtwoord blijft bewaard als je hem uitzet; wijzigen kan alleen met het huidige (optie *Expertwachtwoord wijzigen*). Vergeten: integratie verwijderen en opnieuw instellen. | uit |
| **Schrijven alleen door beheerders** | gebruikers zonder beheerdersrechten zien alles maar kunnen niets wijzigen dat naar de omvormer schrijft; automatiseringen worden niet beperkt | **aan** |
| Tibber-woning | bijnaam van de woning (leeg = eerste) | – |
| Sensor zonneprognose | terugval voor de PV-som over 24 u als er geen reeks is | – |
| Afwezigheidsagenda | afspraken markeren afwezigheid | – |
| Agenda extra verbruik | afspraken markeren tijden met meer verbruik (feesten, voorbereiding) | – |
| Terugleveringsgrens PV, basislast, flexibele last, max. laadvermogen opslag, veiligheidsmarge clipping | opgeslagen, nog zonder effect (voor latere sturingsfuncties) | – |

Alle vermogens in de opties worden in kW ingevoerd.

Beide agenda's zijn **optioneel**. Zonder agenda, met een leeggemaakt veld of als een gekoppelde agenda ontbreekt, loopt alles normaal: er is dan geen afwezigheid en geen extra verbruik, en de dagbalanskaart meldt “Agenda … niet gevonden”. Het veld in de opties leegmaken verwijdert de koppeling.

**Zonneprognose**

| Instelling | Effect | Standaard |
|---|---|---|
| Eigen zonneprognose aan | start aanvragen, leren en overdracht | aan (voorgesteld in de stap) |
| Helling van de panelen | 0 = plat, 90 = verticaal | 35° |
| Oriëntatie van de panelen | 0 = zuid, −90 = oost, 90 = west | 0° |
| Open-Meteo, Forecast.Solar | bronnen zonder account | beide aan |
| Geleerde correctie van de prognose | neuraal netwerk, alleen gebruikt als het de fout aantoonbaar verlaagt (zie 4.5) | aan |
| Prognose invullen in het veld *Sensor zonneprognose* | vult de eigen sensor in als terugval | aan als het veld leeg is |

Wijzigen van helling, oriëntatie of nominaal PV-vermogen zet terug wat de zonneprognose heeft geleerd; Solcast blijft behouden.

**Solcast toevoegen:** maak een gratis hobbyaccount aan, voer het dakvlak in de Solcast-toolkit in, plak de API-sleutel. De sleutel wordt meteen gecontroleerd; daarna kies je het dakvlak. Een lege sleutel verwijdert Solcast.

### 5.2 Entiteiten die je bedient

**Laden uit het net**

| Entiteit | Effect | Bereik, standaard | In het logboek |
|---|---|---|---|
| Laden uit het net modus | uit · prijsgrens · automatisch | uit | [`mode`](#v-mode) |
| Laden uit het net sturing | schrijft het plan naar laadvenster 7 | uit | – |
| Laden uit het net vooruitziend | laadniveau voorspellen in plaats van het gat tot het doel te vullen | uit | – |
| Laden uit het net prijsgrens | drempel in de modus *Prijsgrens* | −20 … 100 ct/kWh, 22 | [`threshold`](#v-threshold) |
| Laden uit het net doel-laadniveau | bovengrens van het laden uit het net | 10 … 100 %, 80 | [`target_soc`](#v-target_soc), [`max`](#v-max) |
| Laadvermogen net, maximaal | bovengrens van het vermogen in het laadvenster (met *Vermogen aanpassen* per interval daaronder) | 0,5 … 20 kW, 3 | [`kw`](#v-kw), [`pct`](#v-pct) |
| Laden uit het net vermogen aanpassen | vol vermogen in het goedkoopste interval, even dure delen het vermogen (minstens 20 % van het nominale vermogen) | aan | [`kw`](#v-kw), [`pct`](#v-pct) |
| Laden uit het net minimaal prijsverschil | voordeel dat een interval minstens moet opleveren | 0 … 30 ct/kWh, 5 | [`threshold`](#v-threshold) |
| Laden uit het net rendement | verliezen bij laden en ontladen | 60 … 100 %, 90 | [`threshold`](#v-threshold) |
| Laden uit het net: zonneprognose meetellen | aandeel van de zonneprognose dat het doel verlaagt | 0 … 100 %, 50 | [`target_soc`](#v-target_soc), [`pv_kwh`](#v-pv_kwh) |
| Laden uit het net prijsopslag | vaste opslag op elke Tibber-prijs | −20 … 40 ct/kWh, 0 | [`price`](#v-price) |
| Laden uit het net verbruiksmarge | veiligheidsmarge op het geleerde verbruik | 0 … 50 %, 10 | [`margin_pct`](#v-margin_pct) |
| Laden uit het net doel automatisch | doel uit de prognose; *doel-laadniveau* wordt het maximum (alleen vooruitziend) | uit | [`frm`](#v-frm), [`to`](#v-to), [`case`](#v-case) |
| Laden uit het net voorzichtigheid leren | past verbruiksmarge en zonneprognose aan na onnodige netladingen en tekorten | aan | [`caution`](#v-caution), [`why`](#v-why), [`mis_kwh`](#v-mis_kwh) |
| Laden uit het net terugleververgoeding | kostencriterium voor het automatische doel (0 = uit) | 0 … 50 ct/kWh, 0 | [`feedin_ct`](#v-feedin_ct), [`cost_eur`](#v-cost_eur) |
| Laden uit het net reserve vullen | laadt een verhoogde reserve uit het net, ongeacht de prijs | aan | [`window`](#v-window) |
| Reserve uit het net bereikt binnen | tijd vanaf het verhogen van de reserve | 1 … 48 u, 12 | – |
| Laden uit het net maximumprijs reserve | boven deze prijs geen laden voor de reserve (0 = geen grens) | 0 … 100 ct/kWh, 0 | – |
| Laden uit het net vasthouden in goedkope uren | houdt de lading vast in goedkope intervallen als dat loont (alleen vooruitziend) | aan | [`window`](#v-window) |
| Prijsprognose via internet | haalt beursprijzen en weer op voor de eigen prijsprognose; uit = alleen eigen prijzen | aan | – |
| Prijsprognose in het plan gebruiken | waardeert de uren na de bekende prijzen met de voorzichtige schatting (alleen bij bewezen kwaliteit) | uit | – |

**Zonneverschuiving**

| Entiteit | Effect | Bereik, standaard | In het logboek |
|---|---|---|---|
| Zonneverschuiving modus | uit · automatisch | uit | [`shift`](#v-shift), [`day_type`](#v-day_type) |
| Zonneverschuiving sturing | schrijft de rem naar 0x364D | uit | – |
| Zonneverschuiving remvermogen | laadvermogen tijdens de rem | 0,2 … 6 kW, 1 | [`kw`](#v-kw), [`pct`](#v-pct) |
| Zonneverschuiving laatste vrijgave | tijd waarna nooit wordt afgeremd | 11 … 16 u, 14 | [`release_at`](#v-release_at) |
| Zonneverschuiving terugleveringsgrens | vrijgave als de teruglevering dit aandeel van het nominale PV-vermogen bereikt | 30 … 100 %, 60 | [`reason`](#v-reason) |
| Leren van de zonneverschuiving resetten | wist afwijking en geschiedenis | knop | [`how`](#v-how) |

**Back-upreserve en dagbalans**

| Entiteit | Effect | Bereik, standaard | In het logboek |
|---|---|---|---|
| Back-upreserve automatisch | aan = berekend voorbeeld, uit = de handmatige waarde wordt geschreven | aan | – |
| Back-upmodus | app-modus Back-up (0x3647 = 2) aan/uit | uit | [`mode`](#v-mode) |
| Reserve in back-upmodus | reserve in de back-upmodus (0x3651) | 10 … 100 % | [`soc`](#v-soc) |
| Back-upreserve handmatig | ontlaadgrens net in % | 5 … 95 % | [`target`](#v-target), [`actual`](#v-actual) |
| Drempel donkere windstilte | vanaf deze kans verhoogt het voorbeeld de reserve | 0 … 100 %, 50 | – |
| Dagbalans opnieuw leren | alle geleerde dagen verwerpen en opnieuw evalueren | knop | [`how`](#v-how) |
| Tijd omvormer gelijkzetten · Tijd omvormer lezen | klok van de omvormer instellen of lezen | knoppen | – |

**Belangrijkste sensoren:** laadplan net · zonne-laadverschuiving · dagbalans · nachtverbruik · back-upreserve · beschikbare back-upenergie · back-upreserve niet bevestigd · PV-prognose 24 u · kans op donkere windstilte · zonneprognose 24 u · effectief piekvermogen · activiteitenlogboek · batterijgezondheid · afwijking klok omvormer · vier stroomsensoren (PV, batterij, net, huis).

### 5.3 Registers en beveiligingsregels

- **op** – bedrijfsregisters (vensters, grenzen, app-modus): beschrijfbaar met *Schrijven toestaan*.
- **expert** – apparaatinstellingen: alleen in de expertmodus en pas na invoer van het expertwachtwoord; de ontgrendeling duurt 15 min, een herstart vergrendelt weer; na 5 foute pogingen 15 min pauze. Automatiseringen kunnen de expertmodus niet ontgrendelen.
- **Plausibiliteit:** meldt de omvormer voor een expertinstelling een waarde buiten het gedocumenteerde bereik, dan gebruikt dit apparaat het register waarschijnlijk niet; het wordt dan niet geschreven.
- **Alleen lezen – batterijgrenzen:** laad- en ontlaadeindspanning, onderspanningswaarschuwing, overspanningsbeveiliging, laad- en ontlaadstroomgrens, capaciteit en druppel- en egalisatiespanning (0x3652–0x3659, 0x3664/0x3665). Het SAJ-protocol noemt ze voor loodaccu's, maar de SAJ-app gebruikt ze ook voor hoogvolt-lithiumbatterijen. Ze horen bij het BMS en de installateur en worden alleen getoond; wijzigen alleen in de SAJ-app.
- **Alleen lezen – eilandbedrijf:** 0x3668–0x366A worden als ruwe waarden getoond. Het protocol beschrijft 0/1 niet; sommige apparaten melden 0 V en 0 Hz hoewel noodstroom (UPS) in de app aan staat. Noodstroom wordt in de SAJ-app geschakeld.
- **Niet inbegrepen – PV/MPPT:** PV-start- en uitschakelspanning, MPPT-spanningsbereik en zoekinterval (0x3678–0x367C) horen bij het ontwerp van de PV-strings en de installateur en maken geen deel uit van de integratie.
- **Regels van de netbeheerder** (op, met bevestiging): max. netafname 0x364F (dimmen volgens § 14a EnWG), max. teruglevering 0x3650 en terugleverbegrenzing 0x365A–0x365C (§ 9 EEG of aansluitovereenkomst). Ze blijven instelbaar, maar de waarde moet overeenkomen met de afspraak met de netbeheerder. Wijzigt een persoon de waarde, dan verschijnt eerst een waarschuwing; geschreven wordt pas als dezelfde waarde binnen 2 min opnieuw wordt ingesteld. Elke wijziging staat in het logboek en in een melding.
- **locked** – nooit geschreven (communicatie, beveiliging, netcode, firmware).
- Beveiligingsregels: laadgrens 0x3646 > ontlaadgrens net 0x3644 + 5 en 0x3644 > grens eilandbedrijf 0x3645 + 5.
- Elke schrijfactie wordt op bereik gecontroleerd, gebruikt lezen-wijzigen-schrijven voor gedeelde registers en wordt teruggelezen.
- Snelle wijzigingen van dezelfde waarde (bijvoorbeeld een schuifregelaar die twee keer achter elkaar wordt verschoven) gaan niet verloren: terwijl een schrijfactie loopt, wordt direct daarna alleen de nieuwste waarde geschreven. Een waarde die wordt geschreven, telt nooit als "gewijzigd door een ander systeem".

---

## 6. Leervoortgang

Elk lerend deel toont in zijn kaart een balk met procent en hoeveelheid. 100 % betekent dat het deel de hoeveelheid gegevens heeft waarvoor het is ontworpen; daarna leert het verder.

| Leerder | Kaart | vol bij | bruikbaar vanaf |
|---|---|---|---|
| Dagtype | dagbalans | 7 dagen | 3 dagen |
| Verbruiksprofiel per uur | dagbalans, laden uit het net | 14 dagen thuis | 3 dagen |
| PV-profiel per uur | dagbalans, laden uit het net | 7 dagen | 3 dagen |
| Dagverbruik (reserve, terugval zonder nachtverbruik; gemiddelde van de laatste 7 dagen) | laden uit het net | 14 dagen | 1 dag (daarvoor: maandgemiddelde) |
| Vrijgavetijd | zonneverschuiving | 14 dagen | meteen (afwijking 0) |
| Fout en factor per bron | zonneprognose | 300 waarden per vooruitblikklasse | meteen (startwaarden) |
| Effectief piekvermogen | zonneprognose | 200 waarden | meteen (nominaal vermogen) |
| Restfoutanalyse | zonneprognose | 30 dagen | hints per groep vanaf 30 waarden |
| Geleerde correctie | zonneprognose | 60 dagen (elk met minstens 8 kwartieren) | vanaf 60 dagen, alleen bij minstens 3 % minder fout |
| Schaduwkaart | zonneprognose | alle zonnestanden van het jaar (ongeveer 160 op 51° NB) | per stand vanaf 5 waarden |
| Veroudering (drift) | zonneprognose | 365 dagen | na een jaar |
| Extra verbruik (agenda) | dagbalans, laden uit het net | 24 uur in afspraken met extra verbruik | meteen (startwaarde 1,3) |

Eén waarde is één kwartier met daglicht; in de winter komen er per dag ongeveer 25–35 samen, in de zomer meer. Het piekvermogen telt alleen kwartieren met ≥ 150 W/m² instraling, in de winter veel minder.

---

## 7. Kaarten en dashboard

**Dashboard "PV-installatie".** De integratie maakt het bij de eerste start aan en zet het in de zijbalk. Twee opties onder *Configureren*:
- **Dashboard "PV-installatie" automatisch in de zijbalk aanmaken** (aan): uit haalt het uit de zijbalk; de indeling blijft opgeslagen.
- **Dat dashboard alleen aan beheerders tonen** (uit). Bij meerdere systemen geldt het zodra één het aan heeft.

**Tabblad "Activiteitenlogboek".** Het tabblad helemaal rechts van het dashboard "PV-installatie" bevat het activiteitenlogboek met zijn drie detailniveaus (zie 4.6). Het overzicht toont de gebeurtenissen niet meer.

**Dashboard "Wanddisplay"** (`/saj-wall`). Voor kleine wanddisplays zoals de Shelly Wall Display: vijf pagina's (Nu, Batterij, Netladen, Prognose, Sturing), elk precies één scherm, grote getallen en knoppen, zonder scrollen; de balk onderaan wisselt van pagina. De integratie maakt het aan zoals het dashboard "PV-installatie".

**Dashboard "Expert"** (`/saj-expert`). Alleen voor beheerders en alleen als de expertmodus aan staat. De kaart toont alle apparaatinstellingen met register, huidige waarde en beschrijving. Ze zijn pas te wijzigen na invoer van het expertwachtwoord; na 15 min of met **Vergrendelen** is het weer voorbij. Zonder kaart: de acties `ampere_modbus.unlock_expert` en `ampere_modbus.lock_expert` (alleen beheerders). Daaronder toont het onderdeel **"Alleen lezen – batterijgrenzen en eilandbedrijf"** de waarden uit 5.3; ze zijn ook vóór het ontgrendelen zichtbaar en kunnen daar niet worden gewijzigd.

**Leesbaarheid.** Alle kaarten gebruiken een lettergrootteschaal naar de tekststijlen van Apple: lopende tekst 16 px, bijtekst 15 px, assen, legenda's en opmerkingen 13 px (niets kleiner), titels 20 px, kerngetallen 22 px. Labels in grafieken hebben een rand in de kleur van de kaart, zodat geen lijn door tekst loopt. Het huisbeeld gebruikt bijna de hele breedte en heeft grotere letters.

Wijzig je het dashboard zelf (kaarten verplaatsen, tabbladen toevoegen), dan blijft het zo, ook na updates. Zolang je niets wijzigt, brengt een update de nieuwe indeling. De actie **Dashboard opnieuw opbouwen** (`ampere_modbus.rebuild_dashboard`, alleen beheerders) zet het bewust terug naar de indeling van de geïnstalleerde versie. Het staat niet in de lijst onder Instellingen → Dashboards, omdat de integratie het beheert. Heb je het dashboard eerder met de hand geplakt, verwijder dan het oude of schakel de optie uit.

| Kaart | Inhoud |
|---|---|
| `saj-house-card` | het hele systeem als beeld: huis met PV, batterij, meter en Home Assistant, actuele waarden, energielijnen bewegen in de richting van de stroom, vulniveau van de batterij, PV-panelen helder naar vermogen, statusringen op omvormer en batterij, toestand van het net (netgekoppeld/eilandbedrijf) en internet, zon en maan (met fase) bewegen langs de hemel, tikken opent de details |
| `saj-overview-card` | wat de batterij nu doet en waarom, vermogen in de tijd, totalen, gebeurtenissen |
| `saj-grid-charge-card` | prijzen, drempels, plan (blauw = laden voor de prijs, oranje = laden voor de reserve, blauwgroen = vasthouden), laadniveauprognose, back-upreserve met schakelaar en terugmelding, onnodige netlading, leervoortgang |
| `saj-shift-card` | dagbeslissing, rem, vrijgave, geschiedenis, leervoortgang |
| `saj-solar-card` | metaprognose, bronnen met statuslampje, prognose tegen meting, nauwkeurigheid, installatie, leervoortgang |
| `saj-wall-card` | één pagina van het wanddisplay (optie `page`: jetzt, speicher, netzladen, prognose, steuern) |
| `saj-expert-card` | apparaatinstellingen achter het expertwachtwoord (ontgrendelen, waarden schrijven, vergrendelen) |
| `saj-balance-card` | dagbalansen, nachtverbruik, overschot, dagtype, leervoortgang, schaduwbalans van de batterij |
| `saj-battery-card` | batterijgezondheid, SOH, temperatuur, cycli |
| `saj-clock-card` | klok van de omvormer en afwijking |

Elke kaart vindt haar sensor zelf en volgt de taal van je profiel (Nederlands, Duits, Engels, Chinees, Japans; andere talen krijgen Engels). De knop **?** rechtsboven opent deze handleiding bij het passende hoofdstuk.

---

## 8. Veiligheid en samenwerking met andere systemen

- **Batterij nooit naar het net:** de integratie bevat geen instellingen voor ontladen naar het net (zie 4.9). De schaduwbalans controleert doorlopend dat de batterij niet teruglevert.
- **Expertwachtwoord:** apparaatinstellingen zijn alleen na invoer van het wachtwoord beschrijfbaar, regels van de netbeheerder (§ 14a EnWG, § 9 EEG) alleen met bevestiging (zie 5.3). Het wachtwoord wordt nooit als platte tekst opgeslagen en er is geen weg omheen – ook niet voor beheerders of automatiseringen.
- **Schrijven staat standaard uit.** Schakel het KiwiGrid/EKD-HEMS uit voordat je een sturing inschakelt, anders overschrijven beide systemen elkaar.
- **Alleen beheerders schrijven** (optie, standaard aan): registers, laden uit het net, zonneverschuiving, reserve en `set_forecast` weigeren wijzigingen door gebruikers zonder beheerdersrechten; automatiseringen en scripts zonder gebruiker blijven toegestaan. Elke schrijfactie noemt de gebruiker in het log.
- **Geen schrijfstormen**: na een fout wachten laden uit het net, zonneverschuiving en reserve 5 min, daarna telkens twee keer zo lang tot 2 u; een geschonden laadniveauregel wordt pas na een wijziging opnieuw geprobeerd. Daarbovenop geldt een schrijfbudget van hoogstens 20 schrijfacties per register per uur en 150 per dag. Herstellen (laadvenster uit, oorspronkelijke modus en laadvermogen) wordt nooit door het budget geblokkeerd.
- **Herstart en opnieuw laden**: stoppen, verwijderen en opnieuw laden wachten op een lopende stap en herstellen daarna (rem, laadvenster).
- **Antwoorden van de prognoseleveranciers** worden op grootte en plausibiliteit gecontroleerd; een laat Modbus-antwoord wordt nooit als antwoord op de volgende aanvraag aangenomen.
- De integratie herkent wijzigingen door anderen bij het laden uit het net en schakelt die sturing uit; de handmatige reserve schrijft hoogstens elke 10 min opnieuw. De zonneverschuiving controleert 0x364D alleen voor het afremmen (is die al lager, dan remt ze die dag niet).
- Als Home Assistant stopt, herstellen laden uit het net en zonneverschuiving wat ze hebben gewijzigd; de handmatige reserve houdt bewust haar waarde. Laad- en vasthoudvensters gelden alleen voor de weekdag van vandaag en eindigen in de omvormer op de geschreven tijd, ook als Home Assistant uitvalt. Masker en app-modus blijven dan ingesteld; blijft Home Assistant langer uit, dan geldt het venster de volgende week op dezelfde weekdag opnieuw. Bij de volgende start herstelt de integratie ze.
- **Netwerk:** Modbus TCP heeft geen aanmelding. Zet de omvormer in een eigen netwerksegment en stel poort 502 nooit open voor internet.
- **Privacy:** de locatie van Home Assistant gaat alleen naar de prognoseleveranciers; de Solcast-sleutel blijft in de opties.

---

## 9. Problemen oplossen

| Symptoom | Oorzaak en oplossing |
|---|---|
| Kaart: "Custom element doesn't exist" | oude cache van de frontend: browser opnieuw laden, cache in de app wissen |
| Kaart: "Geen … sensor gevonden" | entiteit uitgeschakeld of functie uit; inschakelen |
| "Schrijven is uitgeschakeld in de opties van de integratie" | *Configureren* → *Schrijven toestaan* |
| "De klok van de omvormer wijkt … af" | *Tijd omvormer gelijkzetten* |
| "Een ander systeem heeft de instellingen overschreven" | het andere HEMS of de app uitschakelen |
| Bron van de zonneprognose rood | leverancier niet bereikbaar of sleutel fout; de fouttekst staat naast de bron |
| Zonneprognose toont niets | prognose inschakelen in de opties en een bron kiezen |
| Dagbalans blijft op "leert" | heeft de recorder en 3 volledige dagen nodig |
| Back-upreserve niet geschreven | beveiligingsregel geschonden (de melding noemt de grenzen) of schrijven uit |
| Een verhoogde reserve wordt niet geladen | modus *Uit*, schakelaar *Laden uit het net reserve vullen* of *Laden uit het net sturing* uit, maximumprijs te laag, minder dan 3 % ontbreekt, of de reserve stond al voor de update zo hoog (alleen een nieuwe verhoging start de termijn) |
| De batterij houdt nooit vast | alleen in de vooruitziende modus; ze houdt alleen vast bij een voordeel van minstens 5 ct, dus als er duurdere uren volgen en de batterij het anders niet zou volhouden |
| Extra verbruik heeft geen effect | agenda gekoppeld in de opties? effect alleen in de vooruitziende modus en alleen tijdens de afspraak (de 2 u bepalen alleen of de dag buiten het normale profiel blijft) |

Gedetailleerde logs: voeg in `configuration.yaml` onder `logger:` de regel `custom_components.ampere_modbus: debug` toe.

---

## 10. Vooruitblik

Gepland (zie [dev_strategy.md](../../dev_strategy.md), Engels):
- Nieuwe verbindingslaag in `hub.py`, volledig los van de oorspronkelijke code.
- EEBUS-interface naar de stuurkast: de integratie ontvangt de vermogensgrenzen van de netbeheerder (verbruik volgens § 14a EnWG, teruglevering volgens § 9 EEG) met heartbeat en failsafe en begrenst laden uit het net en teruglevering daarop. Koppelen in de installatiewizard.
- Stuurbare verbruikers volgens § 14a EnWG en afrekening van gemengde opslag (MiSpeL) om het EKD-HEMS te vervangen.
- Automatische back-upreserve die 0x3644 zelf instelt uit donkere windstilte en nachtverbruik.
- Eigen prijsprognose voorbij de bekende Tibber-prijzen (tot ongeveer +48 u), op basis van wind-, zonne- en verbruiksprognoses. Zo ziet het plan dure uren eerder.
- Restfoutanalyse van de zonneprognose met hints op systematische fouten; een neuraal netwerk na ongeveer 60 dagen gegevens (met eigen leervoortgang).
- Het wanddisplay verder verfijnen (pagina's, bediening op de Shelly Wall Display).
- Meer talen: na Nederlands volgen Italiaans en Spaans.

---

## 11. Begrippen

| Begrip | Betekenis |
|---|---|
| SOC | laadniveau van de batterij in % |
| Ontlaadgrens net | laadniveau tot waar de batterij ontlaadt zolang het net er is (0x3644) |
| Grens eilandbedrijf | laadniveau tot waar de batterij ontlaadt bij een stroomstoring (0x3645) |
| P10 / P25 / P50 / P90 | prognosewaarden die met 10 / 25 / 50 / 90 % kans niet worden overschreden |
| Heldere-hemel-energie | PV-energie onder een wolkeloze hemel; de maatstaf voor fouten |
| Donkere windstilte | een periode met weinig zon en wind (Duits: Dunkelflaute) |
| Vooruitblikklasse | afstand tussen prognose en doeltijd: 0–6 u, 6–24 u, 24–48 u |
| Reserve vullen | laden uit het net tot een verhoogde reserve, ongeacht de prijs, binnen de termijn |
| Vasthouden | de batterij ontlaadt niet, het huis draait op het net (laadvenster met 1 % vermogen) |
| Extra verbruik | een tijd met meer verbruik (feest, voorbereiding), uit een eigen agenda |
| Onnodige netlading | energie die 's nachts uit het net werd geladen en de volgende dag als zonnestroom moest worden teruggeleverd omdat de batterij vol was |

---

## 12. Bijlage A – Veldtests

De veldtests (FT-01 … FT-25) met stappen en verwachte resultaten staan in de [Engelse handleiding, bijlage A](user-guide.en.md#12-appendix-a--field-tests-open-tests). Ze kunnen alleen op de echte installatie worden uitgevoerd; resultaten worden per test-ID gemeld.

---

## 13. Bijlage B – Variabelen in het activiteitenlogboek

Deze lijst legt elke variabele uit die niveau 3 van het activiteitenlogboek als `naam = waarde` toont. In de kaart van het activiteitenlogboek linkt elke naam naar zijn rij hier; in de handleiding vind je hem met de zoekfunctie van de browser. De tabellen in [2.2](#22-architectuur-met-invoer-en-uitvoer) en [5.2](#52-entiteiten-die-je-bedient) noemen in de kolom *In het logboek* welke variabelen bij een grootheid of instelling horen. Lege waarden laat het logboek weg.

<!-- log-variables:begin (generated by tools/build_docs.py from tools/log_variables.py) -->
| Variabele | Eenheid | Betekenis | Gebeurtenis |
|---|---|---|---|
| `actual` | % | werkelijke ontlaadgrens net 0x3644, uitgelezen uit de omvormer | Back-upreserve geschreven / wijkt af |
| `avg_price` | ct/kWh | gemiddelde prijs van de geplande netlading | Laden uit het net gestart / aangepast / beëindigd |
| `basis` | – | basis van de vrijgave: live (lopende controle), backtest (nabeoordeling op de geleerde dagen) of none | Prijsprognose: kwaliteit gewijzigd |
| `below` | % | volgende lagere geteste stap (raster van 5 %) | Automatisch doel-laadniveau gewijzigd |
| `bt_days` | dagen | dagen in de nabeoordeling | Prijsprognose: kwaliteit gewijzigd |
| `by_user` | – | true = door een persoon gewijzigd (bevestigd), false = door een automatisering of de integratie | Instelling van de netbeheerder gewijzigd |
| `capacity_kwh` | kWh | bruikbare batterijcapaciteit in de berekening | Automatisch doel-laadniveau gewijzigd |
| `case` | – | soort reden: soc = laadniveau (of ontlaadgrens + 5 %) al op het maximum, covered = behoefte gedekt, partial = slechts deels gedekt, max = alleen het maximum dekt, cost = kostencriterium | Automatisch doel-laadniveau gewijzigd |
| `caution` | 0,4–1,0 | geleerde voorzichtigheid (1,0 = zoals ingesteld) | Automatisch doel-laadniveau gewijzigd |
| `cost_below_eur` | € | kosten van de volgende lagere stap (kostencriterium) | Automatisch doel-laadniveau gewijzigd |
| `cost_eur` | € | kosten bij het gekozen doel: laden uit het net + latere netenergie op dure tijden − vergoeding teruggeleverde PV | Automatisch doel-laadniveau gewijzigd |
| `cost_max_eur` | € | kosten bij het maximum | Automatisch doel-laadniveau gewijzigd |
| `day` | datum | beoordeelde dag | Voorzichtigheid laden uit het net aangepast; Zonneverschuiving gepland / vandaag niet; Zonneverschuiving geleerd |
| `day_type` | – | dagtype: surplus = overschot, tight = krap, deficit = tekort, dark = donkere windstilte, learning = leert nog (< 3 dagen) | Zonneverschuiving gepland / vandaag niet |
| `days` | dagen | dagen met minstens 8 geleerde kwartieren | Correctie van de zonneprognose actief / uit; Prijsprognose: kwaliteit gewijzigd; Prijsprognose / laden uit het net: instelling gewijzigd; Prijsprognose: nabeoordeling |
| `empty_kwh` | kWh | afname uit het net terwijl de batterij op haar ontlaadgrens stond | Voorzichtigheid laden uit het net aangepast |
| `end` | tijdstip | einde van het geschreven laadvenster | Laden uit het net gestart / aangepast / beëindigd; Prijsprognose getraind; Beursprijzen van SMARD |
| `error` | – | fout bij het ophalen: stap en soort fout (bijv. TimeoutError) | Prijsprognose: internetgegevens ontbreken / beschikbaar; Beursprijzen van SMARD |
| `feedin_ct` | ct/kWh | ingestelde terugleververgoeding | Automatisch doel-laadniveau gewijzigd |
| `frm` | % · 0,4–1,0 | waarde ervoor: doel-laadniveau (automatisch doel) of voorzichtigheid (voorzichtigheid aangepast) | Automatisch doel-laadniveau gewijzigd; Voorzichtigheid laden uit het net aangepast; Prijsprognose: andere bron |
| `full_time` | tijdstip | tijdstip waarop de batterij vol was (leeg = niet vol geworden) | Zonneverschuiving geleerd |
| `grid_kwh` | kWh | geplande netenergie (laden uit het net, automatisch doel); bij de voorzichtigheid: 's nachts uit het net in de batterij geladen | Laden uit het net gestart / aangepast / beëindigd; Automatisch doel-laadniveau gewijzigd; Voorzichtigheid laden uit het net aangepast; Laadvermogen gepland |
| `hours` | – | geleerde uren in dit deel | Prijsprognose getraind |
| `how` | – | aanleiding: manual = knop, auto = vanzelf (opgeslagen dagbalans onbruikbaar, opnieuw geleerd) | Leren gereset / dagbalans opnieuw geleerd |
| `key` | – | gewijzigde instelling (schakelaar) | Prijsprognose / laden uit het net: instelling gewijzigd |
| `keys` | – | registers die een ander systeem heeft gewijzigd | Ander systeem heeft de sturing overgenomen |
| `kw` | kW | ingesteld laadvermogen (laden uit het net; bij vasthouden niet het geschreven vermogen) of ingesteld remvermogen (zonneverschuiving) | Laden uit het net gestart / aangepast / beëindigd; Laden vertraagd / rem aangepast |
| `kw_max` | kW | bovengrens van het laadvermogen (*Laadvermogen net, maximaal*) | Laden uit het net gestart / aangepast / beëindigd; Prijsprognose / laden uit het net: instelling gewijzigd; Laadvermogen gepland |
| `kw_min` | kW | ondergrens bij het aanpassen van het vermogen (20 % van het nominale vermogen) | Laden uit het net gestart / aangepast / beëindigd; Prijsprognose / laden uit het net: instelling gewijzigd; Laadvermogen gepland |
| `level_hours` | h | bekende uren achter de niveaucorrectie (werkzaam vanaf 12) | Prijsprognose: niveau aangepast |
| `level_offset_ct` | ct/kWh | niveaucorrectie van het weermodel: mediaan van echte prijs min schatting van de bekende uren (hoogstens ±15 ct) | Prijsprognose: niveau aangepast |
| `mae_base_ct` | ct/kWh | gemiddelde afwijking van „zoals vandaag” (vergelijking) | Prijsprognose: kwaliteit gewijzigd; Prijsprognose: nabeoordeling |
| `mae_ct` | ct/kWh | gemiddelde afwijking van de schatting | Prijsprognose: kwaliteit gewijzigd; Prijsprognose: nabeoordeling |
| `mae_nn_pct` | % | gemiddelde absolute fout van de prognose met correctie, in % van de heldere-hemel-energie (gewogen, laatste 60 dagen) | Correctie van de zonneprognose actief / uit |
| `mae_raw_pct` | % | hetzelfde zonder correctie | Correctie van de zonneprognose actief / uit |
| `margin_pct` | % | werkelijke verbruiksmarge = ingestelde marge × voorzichtigheid | Automatisch doel-laadniveau gewijzigd |
| `max` | % | maximum (schuifregelaar doel-laadniveau) | Automatisch doel-laadniveau gewijzigd |
| `minutes` | min | duur van het eilandbedrijf | Stroomstoring – eilandbedrijf / net hersteld |
| `mis_kwh` | kWh | onnodige netlading van de dag = kleinste van grid_kwh en spill_kwh | Voorzichtigheid laden uit het net aangepast |
| `mode` | – | laden uit het net: off / limit (prijsgrens) / auto; back-upmodus: app-modus 0x3647 (aan: 2 = back-up; uit: vorige modus 0/1/3) | Laden uit het net gestart / aangepast / beëindigd; Back-upmodus aan / uit |
| `need_kwh` | kWh | ontbrekende energie tot het doel-laadniveau | Laden uit het net gestart / aangepast / beëindigd |
| `next_kw` | kW | gepland vermogen van het volgende laadblok | Laden uit het net gestart / aangepast / beëindigd |
| `offset_min` | min | geleerde afwijking van de vrijgavetijd | Zonneverschuiving gepland / vandaag niet; Zonneverschuiving geleerd |
| `ok` | ja/nee | kwaliteit bewezen (≥ 14 dagen en nauwkeuriger dan „zoals vandaag”) | Prijsprognose: kwaliteit gewijzigd; Prijsprognose / laden uit het net: instelling gewijzigd; Prijsprognose: nabeoordeling |
| `pct` | % | laden uit het net: vermogen van het laadvenster in % van het nominale vermogen (vasthouden: 1 %); zonneverschuiving: grens laadvermogen 0x364D in % van het nominale vermogen | Laden uit het net gestart / aangepast / beëindigd; Laden vertraagd / rem aangepast; Vol laadvermogen vrijgegeven; Grens laadvermogen elders gewijzigd |
| `power_plan` | Liste | geplande laadblokken met vermogen: begin–einde · kW · kWh uit het net · gemiddelde prijs in ct/kWh | Laden uit het net gestart / aangepast / beëindigd; Laadvermogen gepland |
| `price` | ct/kWh | stroomprijs nu | Laden uit het net gestart / aangepast / beëindigd |
| `pv_kwh` | kWh | zonneprognose van de komende 24 u (anders de PV-sensor uit de opties), ter informatie; de zoektocht zelf rekent met de PV-reeks per kwartier | Automatisch doel-laadniveau gewijzigd |
| `reason` | – | laden uit het net beëindigd: plan, error, override, off, stop, unload, other; vrijgave: time, export, behind, grid, end, stop, unload, mode_off, control_off | Laden uit het net gestart / aangepast / beëindigd; Vol laadvermogen vrijgegeven; Prijsprognose leert opnieuw |
| `register` | – | adres van het gewijzigde register (hexadecimaal) | Instelling van de netbeheerder gewijzigd |
| `release_at` | tijdstip | geplande vrijgave van het volle laadvermogen | Zonneverschuiving gepland / vandaag niet; Laden vertraagd / rem aangepast |
| `removed_checks` | Zahl | verworpen vergelijkingen van het oude model in de lopende kwaliteitstoets | Kwaliteitstoets van de prijsprognose begint opnieuw |
| `result` | – | resultaat van het ontgrendelen: ok, wrong = verkeerd wachtwoord, blocked = te veel mislukte pogingen, no_password = geen wachtwoord ingesteld | Expertmodus ontgrendeld / ontgrendelen mislukt / vergrendeld |
| `retry_at` | tijdstip | tijd van de volgende poging | Prijsprognose: internetgegevens ontbreken / beschikbaar |
| `rule` | – | regel van de netbeheerder: 14a = § 14a EnWG (netafname dimmen), eeg9 = § 9 EEG of aansluitovereenkomst (teruglevering begrenzen) | Instelling van de netbeheerder gewijzigd |
| `run_ms` | ms | rekentijd van de zoektocht naar het doel | Automatisch doel-laadniveau gewijzigd |
| `saved_pct` | % | oorspronkelijke grens laadvermogen 0x364D, na de rem hersteld | Laden vertraagd / rem aangepast |
| `shaped` | ja/nee | vermogen aangepast: het venster laadt onder de bovengrens | Laden uit het net gestart / aangepast / beëindigd; Laadvermogen gepland |
| `shift` | ja/nee | vandaag verschuiven (true) of niet (false) | Zonneverschuiving gepland / vandaag niet |
| `short` | kWh | netenergie volgens de prognose bij het gekozen doel: op dure tijden plus huisverbruik uit het net tijdens laad- of vasthoudvensters | Automatisch doel-laadniveau gewijzigd |
| `short_below` | kWh | hetzelfde bij de volgende lagere stap | Automatisch doel-laadniveau gewijzigd |
| `short_max` | kWh | hetzelfde bij het maximum | Automatisch doel-laadniveau gewijzigd |
| `soc` | % | laadniveau van de batterij; bij de back-upmodus: reserve in back-upmodus 0x3651 | Laden uit het net gestart / aangepast / beëindigd; Automatisch doel-laadniveau gewijzigd; Stroomstoring – eilandbedrijf / net hersteld; Back-upmodus aan / uit |
| `source` | – | niveau van de schatting: model, profile, yesterday, none | Prijsprognose: internetgegevens ontbreken / beschikbaar |
| `spill_kwh` | kWh | PV die wordt teruggeleverd omdat de batterij vol is (automatisch doel: prognose; voorzichtigheid: gemeten bij laadniveau ≥ 98 %) | Automatisch doel-laadniveau gewijzigd; Voorzichtigheid laden uit het net aangepast |
| `spill_max_kwh` | kWh | hetzelfde bij het maximum | Automatisch doel-laadniveau gewijzigd |
| `spot_source` | – | bron van de beursprijzen: energy-charts of smard | Prijsprognose getraind; Beursprijzen van SMARD |
| `start` | tijdstip | begin van het geschreven laadvenster | Laden uit het net gestart / aangepast / beëindigd; Prijsprognose getraind; Beursprijzen van SMARD |
| `surplus_kwh` | kWh | gemiddeld zonne-overschot van de afgelopen 7 dagen thuis (zonder dagen met extra verbruik) | Zonneverschuiving gepland / vandaag niet |
| `target` | % | doelwaarde ontlaadgrens net 0x3644 (handmatige reserve) | Back-upreserve geschreven / wijkt af |
| `target_soc` | % | gebruikt doel-laadniveau (automatisch of ingesteld) | Laden uit het net gestart / aangepast / beëindigd |
| `tariff_a` | ct/kWh | geleerd vast deel van de omrekening tarief = a + b × beurs | Prijsprognose: niveau aangepast |
| `tariff_b` | – | geleerde factor van de omrekening (bijv. 1,19 met btw) | Prijsprognose: niveau aangepast |
| `tariff_pairs` | – | uren met beurs- en eigen tariefprijs (omrekening beurs → tarief) | Prijsprognose: internetgegevens ontbreken / beschikbaar; Prijsprognose getraind; Prijsprognose: niveau aangepast |
| `threshold` | ct/kWh | prijsdrempel “loont tot” of prijsgrens | Laden uit het net gestart / aangepast / beëindigd |
| `to` | % · 0,4–1,0 | waarde erna (zoals frm) | Automatisch doel-laadniveau gewijzigd; Voorzichtigheid laden uit het net aangepast; Prijsprognose: andere bron |
| `trained_days` | dagen | dagen in het weermodel (bruikbaar vanaf 14) | Prijsprognose: internetgegevens ontbreken / beschikbaar; Prijsprognose getraind; Prijsprognose: andere bron |
| `use_in_plan` | ja/nee | schakelaar *Prijsprognose in het plan gebruiken* | Prijsprognose: kwaliteit gewijzigd |
| `value` | – | geschreven waarde, in de eenheid van de entiteit | Instelling van de netbeheerder gewijzigd; Prijsprognose / laden uit het net: instelling gewijzigd |
| `veto` | ja/nee | de lopende controle (vanaf 3 dagen) spreekt de nabeoordeling tegen | Prijsprognose: kwaliteit gewijzigd |
| `why` | – | reden van de wijziging: mis = onnodige netlading, short = batterij leeg | Voorzichtigheid laden uit het net aangepast |
| `window` | – | soort venster: price = prijs, reserve = reserve vullen, hold = vasthouden | Laden uit het net gestart / aangepast / beëindigd |
<!-- log-variables:end -->

---

## 14. Bijlage C – Kunstmatige intelligentie en de EU AI Act

Stand 2 januari 2027. Dit hoofdstuk is een eigen inschatting van de ontwikkelaar en geen juridisch advies. Bindend zijn de verordening zelf en uiteindelijk de rechtspraak van het Hof van Justitie van de EU; de richtsnoeren van de Commissie helpen bij de uitleg.

### 14.1 Resultaat

- **Twee onderdelen zijn AI in de zin van de AI-verordening (EU) 2024/1689:**
  - de **geleerde correctie van de zonneprognose**, een klein neuraal netwerk,
  - het **weermodel van de prijsprognose**, een naaste-burenmethode die leert uit 90 dagen weer en beursprijzen.
- **Al het andere is regelgebaseerde automatisering of eenvoudige statistiek** en dus geen AI in de zin van de verordening. Daaronder vallen het laadplan uit het net, de automatische doel-laadtoestand, de geleerde voorzichtigheid, de verbruiks- en pv-profielen, de weging van de zonnebronnen en de restfoutanalyse.
- **In de praktijk ontstaan voor dit project geen verplichtingen uit de AI-verordening:**
  - De integratie staat onder een vrije opensourcelicentie (MIT). Ze is geen verboden praktijk en geen systeem met een hoog risico, en valt niet onder artikel 50. Voor zulke systemen geldt de verordening niet (artikel 2, lid 12).
  - Wie haar thuis privé gebruikt, is als natuurlijke persoon in een louter persoonlijke, niet-beroepsmatige activiteit vrijgesteld van de verplichtingen voor gebruiksverantwoordelijken (artikel 2, lid 10).
  - Een hoog risico is er niet. Bijlage III, punt 2, betreft AI-systemen die bedoeld zijn als **veiligheidscomponent** bij het beheer en de exploitatie van kritieke digitale infrastructuur, het wegverkeer of de levering van water, gas, verwarming of **elektriciteit**. De integratie stuurt alleen een privéthuisbatterij achter de netaansluiting en speelt geen rol bij de exploitatie van de elektriciteitsvoorziening. Bovendien zijn de AI-onderdelen geen veiligheidscomponenten in de zin van artikel 3, punt 14 (overweging 55): ze veranderen alleen prognoses; de beschermingsgrenzen zijn vaste regels.
- **Vrijwillig geldt toch:** beide AI-onderdelen zijn uit te schakelen, tonen hun leerstand en werken alleen als ze aantoonbaar beter zijn dan een eenvoudige vergelijkingsregel. Elke beslissing staat met reden in het logboek.

### 14.2 Principe en regels

**Wat is een AI-systeem?** Artikel 3, punt 1, definieert het begrip; de richtsnoeren van de Commissie splitsen de definitie op in zeven elementen. Een AI-systeem is
1. machinegebaseerd,
2. ontworpen om met verschillende niveaus van autonomie te werken,
3. kan na de uitrol aanpassingsvermogen vertonen,
4. gericht op expliciete of impliciete doelstellingen;
5. het leidt uit de ontvangen input af hoe het output genereert,
6. zoals voorspellingen, inhoud, aanbevelingen of beslissingen,
7. die fysieke of virtuele omgevingen kunnen beïnvloeden.

Element 5, het **afleiden** ("inference"), is doorslaggevend. Het onderscheidt AI van gewone software die vaste regels volgt. Technieken die afleiden zijn volgens overweging 12 en de richtsnoeren vooral **machinaal leren** (leren uit data, bijvoorbeeld gesuperviseerd leren en neurale netwerken) en op logica en kennis gebaseerde benaderingen.

**Wat er uitdrukkelijk niet onder valt** (richtsnoeren van de Commissie C(2025) 5053, randnummers 41–51):
- **systemen die wiskundige optimalisatie verbeteren** of lang gevestigde methoden zoals lineaire of logistische regressie versnellen (rn. 42–45);
- **eenvoudige gegevensverwerking** volgens vaste instructies, ook sorteren, filteren, gemiddelden en beschrijvende analyse en visualisatie (rn. 46–47);
- **klassieke heuristieken**, dus regels, ervaringswaarden of zoekmethoden zonder leren uit data (rn. 48);
- **eenvoudige voorspellingssystemen** waarvan de prestatie al met een eenvoudige statistische leerregel haalbaar is – ook als technisch machinaal leren wordt gebruikt –, zoals "historisch gemiddelde" of "zoals vorige week" (rn. 49–51).

**Wanneer geldt de verordening niet, ook al zit er AI in?**
- **Artikel 2, lid 12:** niet voor AI-systemen onder vrije en opensourcelicenties, tenzij ze in de handel worden gebracht of in gebruik worden gesteld als AI-systeem met een hoog risico, als verboden praktijk (artikel 5) of als AI-systeem dat onder artikel 50 valt. De vrijstelling vervalt als de software tegen betaling wordt aangeboden of anders te gelde wordt gemaakt, bijvoorbeeld via betaalde ondersteuning; alleen publiceren op GitHub is geen tegeldemaking (overweging 103).
- **Artikel 2, lid 10:** niet voor de verplichtingen van gebruiksverantwoordelijken die natuurlijke personen zijn en AI gebruiken in het kader van een louter persoonlijke, niet-beroepsmatige activiteit.

**Tijdlijn** (met de wijzigingen door Verordening (EU) 2026/1744, de "Digital Omnibus on AI", van kracht sinds 27 juli 2026):
- sinds 2 februari 2025: definities, verboden (artikel 5) en AI-geletterdheid (artikel 4). Sinds 27 juli 2026 vraagt artikel 4 van aanbieders en gebruiksverantwoordelijken maatregelen om de AI-geletterdheid van hun personeel te bevorderen, maar geen bepaald kennisniveau van individuele personen.
- sinds 2 augustus 2026: transparantieverplichtingen (artikel 50); voor de machineleesbare markering (artikel 50, lid 2) van generatieve systemen die vóór 2 augustus 2026 in de handel zijn gebracht, een overgangstermijn tot 2 december 2026;
- vanaf 2 december 2027: verplichtingen voor systemen met een hoog risico volgens bijlage III;
- vanaf 2 augustus 2028: verplichtingen voor AI met een hoog risico in producten volgens bijlage I.

**Regels die het project zichzelf oplegt** (voor beide AI-onderdelen):
1. De AI verandert alleen **prognoses**, nooit rechtstreeks een schrijfactie naar de omvormer. Tussen prognose en register staan altijd de vaste beschermingsregels: geen ontlading naar het net, minimale laadtoestand, § 14a EnWG en § 9 EEG, de grenzen van de fabrikant.
2. **Alleen met bewijs:** een AI-onderdeel werkt pas als het op de eigen data beter is dan een eenvoudige vergelijkingsregel. Valt het terug, dan werkt het niet meer.
3. **Uit te schakelen** met een eigen schakelaar, zonder dat de andere functies eronder lijden.
4. **Navolgbaar:** leerstand in de kaart; inschakelen, uitschakelen en kwaliteit met reden in het logboek.
5. **Begrensd:** correcties hebben vaste grenzen.
6. **Eigen implementatie** zonder bibliotheken van derden en zonder cloud-AI. Er wordt alleen geleerd uit de eigen meetwaarden en uit vrij beschikbare weer- en beursgegevens, zonder persoonsgegevens van derden.

### 14.3 Details per onderdeel

| Onderdeel | Methode | AI in de zin van de verordening? | Reden | Werking en bescherming |
|---|---|---|---|---|
| Geleerde correctie van de zonneprognose (4.5) | neuraal netwerk 8-8-1, gesuperviseerd leren uit kwartieren | **ja** | machinaal leren uit data; leidt de correctie zelf af (element 5) | alleen prognose; pas na 60 dagen en alleen bij ≥ 3 % minder fout; begrensd op ±30 % van de heldere-hemelenergie; schakelaar *Geleerde correctie van de prognose* |
| Weermodel van de prijsprognose (4.1) | k-naaste buren (K = 25) over wind, zon, temperatuur, dagtype, uur, brugdag; 90 dagen | **ja** (voorzichtige indeling) | gesuperviseerd, op gevallen gebaseerd leren uit data zonder vaste formule; de richtsnoeren noemen de methode niet. Ze valt alleen buiten de eenvoudige voorspellingen (rn. 49–51) zolang ze beter is dan "morgen zoals vandaag" – precies dat is de voorwaarde voor gebruik | alleen prognose; in het plan alleen met de schakelaar *Prijsprognose in het plan gebruiken* en bewezen kwaliteit; voorzichtige waarde P10; laden alleen bij bekende prijs |
| Niveaucorrectie en tariefomrekening (deel van de prijsprognose) | mediaan van de afwijkingen; lineair verband tarief = a + b · beurs | nee (op zich) | eenvoudige statistiek en lineaire regressie (rn. 42, 46) | begrensd op ±15 ct; werkt alleen op het weermodel |
| Terugvalniveaus van de prijsprognose | eigen prijzen van de laatste 28 dagen; "morgen zoals vandaag" | nee | eenvoudige voorspelling (rn. 49–51) | band minstens ±8 % |
| Weging van de zonnebronnen, werkzaam vermogen, schaduwkaart, drift | lopende fouten, factoren, gemiddelden | nee | eenvoudige statistiek (rn. 46, 49–51) | alleen prognose |
| Restfoutanalyse | groepsgemiddelden met standaardfout | nee | beschrijvende analyse (rn. 47) | alleen hints in de kaart |
| Dagtype, verbruiks- en pv-profiel, dagverbruik, meerverbruik, vrijgavetijd | gemiddelden en verhoudingen per uur of dag | nee | eenvoudige voorspelling (rn. 49–51) | startwaarden, leerstand in de kaart |
| Geleerde voorzichtigheid bij laden uit het net | vaste stapregel: na een mislading een stap omlaag, na een tekort een stap omhoog (0,4–1,0) | nee | regel zonder een model te leren (rn. 48) | schakelaar *Laden uit het net voorzichtigheid leren*; logboek |
| Automatische doel-laadtoestand | zoeken over planrondes: elk niveau simuleren, het goedkoopste nemen | nee | klassieke zoekmethode over enkele vaste niveaus met een door mensen vastgelegde kostenregel; geen leren, geen redeneren uit gecodeerde kennis (overweging 12; rn. 46, 48) | het maximum blijft de grens; schakelaar |
| Laadplan uit het net, vermogen aanpassen, vasthouden, reserve, zonneverschuiving | vaste regels en simulatie | nee | vooraf vastgelegde instructies (rn. 46, 48) | beschermingsregels, schakelaars, logboek |

**Als iemand de integratie beroepsmatig gebruikt** (bijvoorbeeld een installateur voor installaties van klanten), geldt de vrijstelling voor privégebruik niet. De indeling als geen hoog risico blijft; subsidiair regelt artikel 6, lid 3, wanneer een in bijlage III genoemd systeem toch geen hoog risico heeft. De opensourcevrijstelling geldt ook voor gewijzigde versies, zolang ze vrij gelicentieerd zijn, niet te gelde worden gemaakt en geen hoog risico hebben. Wie een gewijzigde versie onder eigen naam verspreidt, moet de indeling zelf nagaan (voor de rolwisseling bij systemen met een hoog risico: artikel 25).

**Bronnen:**
- Verordening (EU) 2024/1689 (AI-verordening), artikelen 2, 3 (punten 1, 14, 62), 4, 5, 6, 25, 50, 113, bijlage III, overwegingen 12, 55, 103: https://eur-lex.europa.eu/eli/reg/2024/1689/oj
- Verordening (EU) 2026/1744 (Digital Omnibus on AI), PB van 24 juli 2026, van kracht sinds 27 juli 2026: https://eur-lex.europa.eu/eli/reg/2026/1744/oj
- Richtsnoeren van de Commissie over de definitie van een AI-systeem, C(2025) 5053 van 29 juli 2025: https://ai-act-service-desk.ec.europa.eu/
- Richtlijn (EU) 2022/2557 (weerbaarheid van kritieke entiteiten), artikel 2, punt 4 – artikel 3, punt 62, van de AI-verordening verwijst ernaar voor het begrip "kritieke infrastructuur"
