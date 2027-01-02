**English** · [Deutsch](user-guide.de.md) · [简体中文](user-guide.zh-Hans.md) · [Nederlands](user-guide.nl.md)

# User guide SAJ H2 Storage HEMS

Version 3.16.0. This guide describes the whole system: what it does, how it decides, what every setting does and which behaviour to expect. In Home Assistant it opens from the **?** button in every card.

## Contents
1. [At a glance](#1-at-a-glance)
2. [The whole system](#2-the-whole-system)
3. [Getting started](#3-getting-started)
4. [Concept and rules per function](#4-concept-and-rules-per-function)
5. [All settings and their effect](#5-all-settings-and-their-effect)
6. [Learning progress](#6-learning-progress)
7. [Cards and dashboard](#7-cards-and-dashboard)
8. [Safety and running alongside other systems](#8-safety-and-running-alongside-other-systems)
9. [Troubleshooting](#9-troubleshooting)
10. [Outlook](#10-outlook)
11. [Terms](#11-terms)
12. [Appendix A – Field tests (open tests)](#12-appendix-a--field-tests-open-tests)
13. [Appendix B – Variables in the activity log](#13-appendix-b--variables-in-the-activity-log)
14. [Appendix C – Artificial intelligence and the EU AI Act](#14-appendix-c--artificial-intelligence-and-the-eu-ai-act)

---

## 1. At a glance

| Question | Answer |
|---|---|
| What is it? | A local Home Assistant integration for SAJ H2 hybrid inverters with the SAJ high-voltage battery B2 and the SAJ all-in-one system HS2. It also works with the Ampere.StoragePro (Ampere Storage Pro) storage system in the version with an SAJ inverter; it was sold by Energiekonzepte Deutschland (EKD), which ceased business after insolvency proceedings were opened on 1 December 2026. The older Ampere.Storage (SolarMax) does not fit. It talks to the inverter directly over Modbus TCP – no cloud, no third-party libraries. |
| What does it read? | All registers of the SAJ H2 protocol: PV, battery, grid, meters, settings (about 450 entities, most of them disabled by default). |
| What does it decide? | **Grid charging** at cheap prices, **filling the reserve** after it was raised, **holding** the charge in cheap hours, **solar shift** into the midday peak, **backup reserve** for power cuts. |
| What does it learn? | Daily balance and consumption profile from the long-term statistics, the extra demand of parties and their preparation from the calendar, the quality of each solar forecast source, the effective peak power of your PV plant, the best moment for the solar shift. |
| What does it write? | Only five things, and only if you allow it: charge window 7 (grid charging, filling the reserve and holding), charge power limit 0x364D (solar shift), on-grid discharge limit 0x3644 (manual reserve), the clock, and registers you change yourself. |
| Default? | **Writing is off.** Every control plans first and shows what it would do. |

**The essentials in three sentences:** The integration collects prices, weather forecasts and the measured behaviour of your house, learns from them and decides when the battery is charged, slowed down or saved. Every decision is listed with its reason in the activity log and in the cards. Writing must be allowed explicitly; without it you only see the plan.

---

## 2. The whole system

![System picture: house with PV array, battery and Home Assistant](../images/system-house.en.svg)

How it all fits together: the PV array on the roof delivers direct current (DC) to the inverter in the basement. It charges and discharges the battery and supplies the house through the meter and the grid connection; surplus goes to the grid. Home Assistant runs on a Raspberry Pi and talks to the inverter over the home network (LAN) by Modbus TCP; prices and weather forecasts come from the internet.

### 2.1 Block diagram

![Block diagram](../images/diagram-blocks.en.svg)

The **hub** is the only part that talks to the inverter. It polls cyclically (default every 15 s) and performs every write with range check, protective rules and read-back. The functions (grid charging, solar shift, daily balance, backup reserve, solar forecast, activity log) read its data and hand it write requests.

### 2.2 Architecture with inputs and outputs

![Architecture](../images/diagram-flow.en.svg)

**Inputs**

| Source | Quantity | Unit, rate | used by |
|---|---|---|---|
| Inverter (live) | state of charge, PV, battery, grid and house power, limits, clock | %, kW, every 15 s | all functions |
| Long-term statistics (recorder) | PV, house load, battery charge/discharge, import, export per hour | kWh, hourly | daily balance, consumption profile |
| Absence calendar (optional) | events | – | daily balance, predictive charging |
| Higher-demand calendar (optional) | events | – | daily balance, predictive charging |
| Tibber (optional) | price per interval (hour or quarter hour) | ct/kWh, every 15 min | grid charging |
| Open-Meteo, Forecast.Solar, Solcast (optional) | irradiance on the module plane or PV power, 48 h | W/m², kW, every 30–105 min | solar forecast |
| Open-Meteo satellite | measured irradiance | W/m², every 30 min | plant model of the solar forecast |
| External model (optional) | `pv_kw`, dark-doldrums probability | kW, 0…1, per 15 min | forecast interface |

**Intermediate quantities**

| Quantity | Meaning | Made by | used by | In the log |
|---|---|---|---|---|
| Meta forecast P10 … P90 | PV power per 15 min with band | solar forecast | forecast interface, card | – |
| `pv_kw` (P50) | expected PV power | forecast interface | grid charging (24 h sum) | [`pv_kwh`](#v-pv_kwh) |
| P25 | cautious PV power | solar forecast | predictive charging | – |
| Hourly consumption profile | mean house load and PV per hour of day | daily balance | predictive charging | – |
| Day type | surplus · tight · deficit · dark doldrums | daily balance | solar shift | [`day_type`](#v-day_type) |
| Night need | load from PV end to the next PV start | daily balance | backup reserve | – |
| Higher-demand factor | how much more the house uses during higher-demand events | daily balance | predictive charging | – |
| Reserve deadline | time by which a raised reserve should be reached | grid charging | grid charging | – |

**Outputs**

| Output | Register | Written by | Condition | In the log |
|---|---|---|---|---|
| Charge window 7 (start, end, weekday, power), mask, app mode, operation outside the windows | 0x3604, 0x3647, 0x365F and window 7 | grid charging (also filling the reserve; holding at 1 % power) | *Allow writing* + switch *Grid charging control* | [`start`](#v-start), [`end`](#v-end), [`pct`](#v-pct), [`window`](#v-window) |
| Battery charge power limit | 0x364D | solar shift | *Allow writing* + switch *Solar shift control* | [`pct`](#v-pct), [`saved_pct`](#v-saved_pct) |
| On-grid discharge limit | 0x3644 | backup reserve (manual) | *Allow writing* + *Backup reserve automatic* off | [`target`](#v-target), [`actual`](#v-actual) |
| Clock | time registers | button *Sync inverter time* | *Allow writing* | – |
| Sensors, cards, activity log | – | all | always | – |

---

## 3. Getting started

1. **Install** through the Marketplace (formerly HACS): custom repository `https://github.com/copperowl-at-dusk/SAJH2StorageHEMS` as *Integration*, install, restart Home Assistant.
2. **Set up**: Settings → Devices & services → *Add integration* → SAJ H2 Storage HEMS. Enter the IP address; port 502 and unit ID 2 usually fit.
3. **Dashboard**: comes by itself. After setup the sidebar shows **PV system** (address `/saj-pv`; the former address `/ampere-pv` and the old card types `custom:ampere-…` keep working) with the tabs Overview · Settings · Solar shift · Solar forecast · Maintenance, the whole-system card first. To switch it off or show it to administrators only, see [chapter 7](#7-cards-and-dashboard). By hand it still works with [`dashboards/pv-anlage.yaml`](../../dashboards/pv-anlage.yaml) in the raw configuration editor of an empty dashboard.
4. **Watch**: let it only plan for a few days. The cards show what would happen and why.
5. **Calendars** (optional): create two local calendars in Home Assistant, e.g. “Absence” and “Higher demand”, and link them under *Configure*.
6. **Switch on**: first switch off the KiwiGrid/EKD HEMS, then set **Allow writing** under *Configure* → *Connection, plant and grid charging* and switch on the control you want.
7. **Solar forecast** (optional): *Configure* → *Solar forecast* → switch on, enter tilt and azimuth, choose a source. Add Solcast later in its own step.

---

## 4. Concept and rules per function

### 4.1 Grid charging by price

**Goal:** buy and store electricity when it is clearly cheaper than later.

**Principle:**
1. Prices come from the Tibber action `tibber.get_prices` (refreshed every 15 min, plan every minute).
2. Each interval gets its own threshold "pays off up to": **75 % quantile of the later prices × efficiency − minimum spread**. In mode *Price limit* the threshold is your fixed limit (no minimum spread). If the price estimate counts in the plan, the estimated hours belong to the later prices: then every known interval has a threshold up to the end, and the card continues the orange line as a dotted line over the estimated hours (display only – charging still happens only at known prices). If the estimate does not (yet) count in the plan, the solid line stays the threshold that decides; it ends one hour before the known prices end, because fewer than four later intervals follow. From there the line goes on dotted – in the last hour of the known prices and over the estimated hours – with the threshold that would apply with the estimate (*pays off up to with estimate (not in the plan)*); a vertical step joins both parts. The 10–90 % band is cut at the top when it reaches more than 30 % above all other values (legend: “cut at the top”); tapping shows the exact range. The legend lists only what the chart shows, including *now* and the tapped hour.
3. Only the energy missing up to the **target state of charge** is planned, in the cheapest intervals below their threshold.
4. The PV forecast lowers the target (target charging only): target − 24 h PV sum × *PV credit* / capacity.
5. With control on, the running block is written to **charge window 7**, for today's weekday only. Windows 1–6 stay untouched. Afterwards everything is restored.

**Predictive charging** (switch *Grid charging predictive*): instead of the gap to the target, the planner forecasts the state of charge in 15-minute steps up to the end of the known prices.
- Load per hour from the profile (14 days at home, absence separately) plus *consumption margin*.
- PV per quarter hour from the cautious P25 of the own solar forecast, else from the forecast interface (`pv_kw`), else from the 7-day PV profile.
- The battery discharges down to the on-grid discharge limit (0x3644).
- Neighbouring cheap intervals are valued as a block. Charging happens only if the grid energy avoided later is worth more than the charge cost plus the minimum spread per kWh bought.
- Without a profile (fewer than 3 complete days), target charging applies again.
- Absence and higher demand from the calendars apply per quarter hour, only to the time an event covers.

**Fill the reserve** (switch *Grid charging fill reserve*, mode *Price limit* or *Automatic*):
- If the reserve (on-grid discharge limit 0x3644) is above the state of charge, the missing energy is charged from the grid, **whatever the price**.
- From the moment the reserve is raised, the plan has *Grid charging reserve reached within* hours (default 12 h). In that time it takes the cheapest known intervals.
- *Grid charging reserve price cap* (0 = no cap) acts as an emergency brake.
- Reserve charging stops as soon as the reserve is reached. If an interval also pays off for price reasons, it charges up to the target as usual.
- Once reached, it charges again only when at least 3 % are missing. On the first start or after the update, the existing reserve does not count as raised; only a later raise starts the deadline.
- Below the reserve the inverter does not discharge. The energy stays in the battery for a grid outage until the reserve is lowered.

**Hold in cheap hours** (switch *Grid charging hold in cheap hours*, predictive mode only):
- In cheap intervals the battery can keep its charge; the house then runs on the grid.
- It holds only if the forecast shows that the energy replaces dearer grid power later (minus the minimum spread per kWh). If the battery lasts anyway, it does not hold.
- How: charge window 7 at 1 % power. The window ends in the inverter at the written time, even if Home Assistant fails.
- PV surplus during a hold interval is counted as not stored, to stay on the safe side.

**Adapt power** (switch *Grid charging adapt power*, default: on): *Charging power, maximum* is the upper limit. The plan sets the power per interval:
- The cheapest interval of a charging block charges at full power (up to the limit, e.g. 10 kW).
- Intervals at (almost) the same price (up to 0.5 ct/kWh apart) share the rest of the energy evenly, rounded to 0.5 kW. For that the block may grow into neighbouring intervals at the same price that pay off as well.
- With equal prices later intervals come first, so the battery stands full for a shorter time.
- Never below 20 % of the rated power (at 10 kW: 2 kW), because the inverter works less well below that.
- Energy only moves inside a block; the state of charge at the end of every block stays as planned.
- Why: lower current means less heat and fewer losses. For the ageing of LFP batteries what counts most is how long they stand full and warm; the charging power hardly matters up to about 0.5 C.
- The inverter gets a new charge window when the power changes; small changes (below 10 points of the rated power) are not written. Off = every planned interval at the limit as before.
- In the card the row *Adapt power* shows the current power; tapping the price chart shows the planned power per interval.
- The activity log shows *Charging power planned* with every charging block: start–end · kW · kWh from the grid · average price (level 2; level 3: variable `power_plan`). A new entry comes when the blocks change; if only the power changes, at most every 15 minutes. *Grid charging started / adjusted* carries the same list.

**Own price forecast** (sensor *Price forecast*, switches *Price forecast from the internet* and *Use price forecast in the plan*):
- Prices are known only up to the end of the next day (tomorrow's prices arrive in the early afternoon). For the hours after that the integration estimates the prices itself, up to 48 h ahead: a cautious value (10 %), a middle one and a high one (90 %).
- Three levels; the best available one applies:
  1. **Weather model:** spot price from wind, sun, temperature, day type and hour (similar hours of the last 90 days) and "bridge day or holiday season" (24 Dec – 1 Jan and workdays between a holiday and the weekend), converted into your tariff price with the learned relation tariff ↔ spot. The relation is learned from hours where both the spot price and your tariff price are known; for that the spot prices from yesterday to tomorrow are fetched every 3 h. **Level correction:** the model also estimates the last 36 known hours; the median deviation from your real prices (from 12 hours, at most ±15 ct) is applied to the estimate after them. The card shows it as "weather model, level … ct". Needs the internet and at least 14 days of training data.
  2. **Own prices:** your tariff prices of the last 28 days at the same hour and day type (workday, Saturday, Sunday/holiday); recent days count more. Needs no internet.
  3. **Like today:** today's price at the same hour.
- **Without internet** (or with the switch off) it carries on with level 2 or 3. After an error it tries again after 1 h.
- **In the plan** the estimate counts only if *Use price forecast in the plan* is on (default: off) and the quality is proven: checked on at least 14 days and on average closer than "tomorrow like today". It is checked in two ways: in the **live check** (every estimate made in advance against the price known later) and in the **backtest** on the learned days (for each of the last 30 days the model only uses data at least two days older). The backtest approves the estimate right after training if it is better; from 3 live days on, a worse live result withdraws the approval. Below the switch the card shows the *quality check* with both results; the activity log has the entries *Price forecast: backtest* and *quality changed*. The forecast then values the hours after the known prices at the cautious value. Charging still happens only in intervals with a known price.
- The card shows the estimate dashed with the 10–90 % band, below it the source, the quality and whether it counts in the plan. Tap the price chart: the values of that hour appear above it (known price, or estimate with range). Every estimate has a band of at least ±8 % (at least 1 ct/kWh). Below the switch *Use price forecast in the plan* the card shows the learning state: days checked out of 14 with the likely date, the error so far compared with "like today" and, once proven, "ready – switching on makes sense now". Both switches are in the grid charging card below *Predictive charging* (only while predictive charging is on) and on the device page.
- Data sources (internet only): spot prices from Energy-Charts.info (Fraunhofer ISE), weather from Open-Meteo.com (CC BY 4.0). If Energy-Charts cannot be reached, the spot prices come from SMARD of the Bundesnetzagentur (CC BY 4.0, Bundesnetzagentur | SMARD.de). Energy-Charts sends the licence of the prices per bidding zone; the card shows exactly that text. Depending on the zone the prices are free to use (e.g. CC BY 4.0, Bundesnetzagentur | SMARD.de) or for private and internal use only – enough for running your own home. 10 fixed places in Germany are queried; no data of your home is sent.

**Automatic target state of charge** (switch *Grid charging target automatic*, predictive only):
- The *target state of charge* slider becomes the **maximum**. The plan searches, in 5 % steps, the lowest target that avoids as much expensive grid power as the maximum. Charging more would only buy grid power that the sun delivers the next day anyway.
- The search runs at most every 15 min or when prices, maximum, state of charge or caution change. Its run time is in the attribute `target_auto_ms` of the plan sensor.
- Each change is logged with a **reason**, for example: "With this target the forecast shows the battery lasting without expensive grid power until PV refills it (PV forecast 7.6 kWh) … At 65 % another 1.4 kWh would come from the grid at expensive times." Level 3 of the log shows all numbers behind it.
- The SOC forecast of the card shows the automatic target (dashed), the maximum (dotted) and, in beige between them, the **reserved PV storage**.

**Cost criterion** (slider *Grid charging feed-in tariff*, 0 = off): with a feed-in tariff set, the automatic target takes the **cheapest** of all steps: cost of grid charging + later grid energy at expensive times − tariff for PV fed in with a full battery. So the plan does not charge expensively at night when the energy would have to be fed in for a few cents the next day. The reason names the cost of the chosen target and its neighbours.

**Mis-charge and learned caution** (switch *Grid charging learn caution*, default on):
- **Mis-charge** per day = the smaller of "charged into the battery from the grid at night" (12:00 the day before to 12:00) and "PV fed in during the day because the battery was full" (state of charge ≥ 98 %). The card shows the last days and the 14-day total.
- **Shortfall** per day = grid energy while the battery stood at its discharge limit.
- After each day the integration adjusts the **caution**: after a mis-charge (from 0.5 kWh) without shortfall one step less, after a shortfall (from 1 kWh) without mis-charge one step more. Caution 1.0 = as set; it drops to 0.4 at most. Less caution makes the consumption margin smaller (margin × caution) and uses a PV forecast between P25 and P50 instead of the cautious P25.
- Every adjustment is logged with its reason. Off = consumption margin and PV forecast as set.
**Expected behaviour:**
- At night or at midday with low prices a charge block appears; the card shows price, threshold and advantage.
- If, per the forecast, the battery lasts until the end of the known prices (predictive mode only), nothing is planned ("Battery lasts").
- If another system overwrites the values, the control switches itself off and says so.
- If the inverter clock is off by more than 3 min, no window is set.
- After raising the reserve an orange block “charging for the reserve” appears; it ends as soon as the reserve is reached.
- While holding, the card shows teal intervals and the status “Holding”.

### 4.2 Solar shift

**Goal:** on sunny days charge slowly in the morning so the battery takes the midday peak. The export peak drops, the battery still gets full.

**Rules:**
- Shifting only with day type *surplus* (7-day mean) and surplus ≥ 1.5 × free battery capacity.
- Planned release = middle of the learned PV window − 90 min + learned offset. Bounds: PV start + 1 h … min(latest release, PV end − 3 h).
- Early release when export comes within 300 W of the feed-in limit, when the battery falls behind or when grid charging runs.
- Learning: full more than 3 h before PV end → next time 30 min later. Not full → 60 min earlier. Limit ±180 min.

**Expected behaviour:** at most two writes per day (brake on, brake off). On dull days nothing happens.

### 4.3 Daily balance and absence

**Goal:** understand how much the house needs at night and how much the sun leaves over.

**Rules:**
- Day = hours with PV ≥ 0.05 kWh (no sunrise tables needed).
- Night need = house load from PV end to the next PV start. Solar surplus = export + battery charge in the PV hours without grid charging.
- Day type from 7-day means: surplus (≥ 1.5 × night need), tight, deficit, dark doldrums (surplus < 20 % of the night need).
- A day is *absent* if a calendar event covers at least half of its night. Absent days are learned separately.
- **Higher demand** (second calendar, e.g. parties or their preparation): an event of at least 2 h marks its day. Such days stay out of the normal means and profiles.
- How much more the house uses during these times is learned hour by hour against the normal profile. Until there is enough data, the start value is 1.3 (30 % more); allowed range 0.8 to 4.
- The forecast for predictive charging uses this factor during the event times.

**Expected behaviour:** past weeks are available at once because the long-term statistics are read. The day type appears after 3 complete days.

### 4.4 Backup reserve

**Minimum charge (since 3.9.5):** in the expert dashboard you set two lower limits, both 10–80 %: *Minimum charge on the grid* (0x3644) and *Minimum charge off-grid* (0x3645, discharge limit in a power cut). Both are written to the inverter while expert mode is unlocked. The calculated and the manual reserve never go below the on-grid minimum and never below 10 %; a lower manual reserve is raised. The reserve counts from the off-grid minimum (available in a power cut = state of charge − off-grid limit). The grid charging card shows both values. The rule on-grid > off-grid + 5 % still applies.

**Goal:** keep enough energy for a power cut.

**Principle:** reserve (kWh) = (on-grid discharge limit 0x3644 − off-grid limit 0x3645) × capacity. Below the on-grid discharge limit the battery stops discharging while the grid is there; the rest is ready for a power cut.

**Automatic (preview):** when the dark-doldrums probability reaches the *dark-doldrums threshold*, the card shows the reserve for 12 h of the learned night load × 1.2. Nothing is written yet.

**By hand:** switch *Backup reserve automatic* off, set *Backup reserve manual* (5–95 %, the card shows the kWh). The integration writes 0x3644 and checks the protective rules (value > off-grid limit + 5 and < charge limit − 5). If another system changes the value, it writes again after 10 min, with doubling intervals up to 6 h if it keeps changing.

**Fill the reserve:** if the new reserve is above the state of charge, grid charging charges the missing energy from the grid by the deadline (switch *Grid charging fill reserve*, see 4.1). The inverter itself does not charge below 0x3644, except in app mode Backup.

**Backup mode** (switch *Backup mode*, slider *Backup mode reserve*): sets the app mode 0x3647 to Backup (value 2) and writes the reserve 0x3651 (at least 10 %). Off restores the previous app mode. During a grid charge window the integration keeps the request and applies it after the window. The card shows for each limit with ✓, ⚠ or ✗ and the time whether the inverter confirmed the value.

**Expected behaviour:** back on *automatic*, the last written value stays in the inverter. Without *Allow writing* the card says "Writing is off".

**Inverter feedback** (grid charging card, below the reserve): on grid or off grid (power cut, from the inverter state 0x4004, every 15 s), the active app mode (0x4022, with a hint when it differs from the set 0x3647), a bar with state of charge, off-grid limit and reserve, and the energy available in a power cut ((state of charge − off-grid limit) × capacity). Below it target and actual of 0x3644, 0x3645, 0x3646 and 0x3651 (read every 5 min, read back right after each write): ✓ with time = written and confirmed, ✗ = the inverter reports another value (with reason), "read" = no target. Plus the binary sensor *Backup reserve not confirmed* (problem while target ≠ actual), the sensor *Backup energy available* and activity-log events (“Power cut – off-grid operation”, “Grid back” with duration, reserve written, reserve differs); the overview card shades off-grid operation in its chart.

### 4.5 Solar forecast

**Goal:** the best possible PV forecast for 48 h in 15-minute steps, adapting itself to winter, summer and your plant.

**Principle:**
1. **Sources** (own requests): Open-Meteo DWD ICON (irradiance on the module plane), Forecast.Solar public (today and tomorrow), Solcast hobbyist (optional, at most 8 requests per day). Satellite irradiance serves as measured reference.
2. **Error per source:** every forecast is archived with its lead time (0–6 h, 6–24 h, 24–48 h) and compared with the measured PV. Errors count relative to the clear-sky energy so winter and summer weigh alike. Memory: half-life 21 days.
3. **Meta forecast:** each source is corrected by its learned factor and weighted with 1 / error variance. The most accurate source gets the largest weight. Result: P10 … P90.
4. **Plant model:** a Kalman filter compares measured PV with the satellite irradiance and estimates the **effective peak power** (module power × system losses). After one year its trend (ageing) follows. A shading map by sun position collects the rest. Snow or outages are rejected.
5. **Hand-over:** P50 to the forecast interface, P25 to predictive charging. An external `set_forecast` from the last 6 h is not overwritten at the forecast interface; predictive charging still uses the own P25.

**Signal flow:** the forecast path (orange) rebuilds the meta forecast from the sources every 5 minutes and hands it over after new data, at least every 15 minutes. The learning path (green) compares it with the measurement and adjusts weights and plant model.

![Solar forecast: signal flow](../images/diagram-solar.en.svg)

**How the weighting works:** each source is first corrected for its known tendency to over- or underestimate (factor *a*). Then it counts the more, the smaller its recent errors were: weight = 1 / σ². A source with half the error gets four times the weight.

Worked example for one quarter hour (clear-sky power 4 kW, made-up numbers):

| | Forecast.Solar | Open-Meteo |
|---|---|---|
| raw forecast | 2.0 kW | 2.4 kW |
| factor *a* (learned) | 0.90 | 1.05 |
| corrected | 1.80 kW | 2.52 kW |
| error σ (share of clear-sky power) | 15 % | 20 % |
| weight 1/σ² | 44 | 25 |
| share | 64 % | 36 % |

- **P50** = (44 × 1.80 + 25 × 2.52) / 69 ≈ **2.06 kW**.
- **Band:** spread of the best source: 15 % × 4 kW = 0.6 kW. With ±1.28 σ: **P10 ≈ 1.29 kW**, **P90 ≈ 2.83 kW**.

**How *a* and σ² are learned:** when a quarter hour is over, the integration compares every forecast with the measured energy. *a* is the factor with which the forecast matches the measurement best on average (least-squares line through the origin), limited to 0.5–1.6. A source that is always 10 % too high ends up at about 0.9. σ² is the spread of the error that remains after the correction with *a*.

**Rules behind it:**
1. **Fair across the seasons:** all errors are divided by the clear-sky energy of the quarter hour. 0.2 kWh off in December weighs as much as 0.8 kWh off in June if both are 20 % of what was possible.
2. **Recent, not forever:** older quarter hours lose weight. After 21 days one counts half, after 42 days a quarter. Forgetting runs by clock time, nights do not interrupt it.
3. **Careful start:** a new source starts with an assumed spread of 20 % and *a* = 1, counted like 20 quarter hours. A single lucky hit does not make it the favourite.
4. **Separate by lead time:** every source has three statistics (0–6 h, 6–24 h, 24–48 h). A source can lead for this afternoon and hardly count for the day after tomorrow.
5. **Band deliberately wide at first:** the sources use similar weather models and are often wrong together. So the spread of the best source applies first. From 50 evaluated quarter hours in the same lead class on, the measured spread of the meta forecast itself applies, never narrower than about 71 % (√0.5) of the best source. Upwards the band is capped at 1.3 × the clear-sky power (but never below P50).
6. **Not learned:** quarter hours with a sun elevation below 5° or almost no possible energy.

Technical description with formulas and code references: [SOLAR_FORECAST.md](https://github.com/copperowl-at-dusk/SAJH2StorageHEMS/blob/main/custom_components/ampere_modbus/SOLAR_FORECAST.md).

**Residuals and learned correction (since 3.9.0):**
- **Residual analysis:** every finished quarter hour compares the day-ahead forecast (P50, without correction) with the measured PV. The deviation in % of clear-sky energy is collected by time of day, sun elevation, month, sky (overcast, mixed, clear) and temperature (memory 60 days). If a group with at least 30 values is off by at least 5 % on average and clearly beyond chance (more than two standard errors), the card shows a **hint**, e.g. "12–13 h: under-estimated by 8 %". This reveals systematic errors such as shading at certain times or an over-rated output in hot weather.
- **Effective power:** the plant tile also shows the learned peak power in % of the rated power. A value well below 100 % for months points to losses (soiling, a fault, ageing); the trend per year appears as drift after one year of data.
- **Learned correction:** a small neural network (8 inputs: forecast relative to clear sky, sun elevation, sun position relative to the modules, season, time of day, temperature; 8 hidden units) learns from the same quarters how far the forecast is off. It is written in-house, without third-party libraries.
- **Only when it demonstrably helps:** the network is scored before every learning step (it has not seen the quarter yet). The correction is used only after 60 days of data and only while it lowers the mean error by at least 3 %. It shifts the whole band and is limited to ±30 % of clear-sky energy. When it becomes active or is switched off again, the activity log records it with the reason.
- **Switching off:** *Configure* → *Solar forecast* → *Learned correction of the forecast*. The residual analysis always runs.
- **Classification:** the network is a learning model and so the first AI component in the sense of the EU AI Act; it only changes the forecast, never a write directly. The classification is in [Appendix C](#14-appendix-c--artificial-intelligence-and-the-eu-ai-act).

**Status light per source:** green = up to date · yellow = not up to date, still used · red = not reachable, not used · grey = off. Only green and yellow sources are used.

**Expected behaviour:** the forecast works after the first source is set up. In the first days all weights are similar; over time the most accurate source dominates. The card shows the day-ahead forecast (6–24 h lead) as a dashed line over the measured PV, with the deviation.

### 4.6 Activity log and overview

Every decision is logged with its reason (180 days, survives restarts): grid charging started and changed (the plan text names the cause: price, reserve or hold), ended (with the reason: plan, error, another system, control off, restart); daily decision, brake and release of the solar shift; learning steps; take-over by another system; problems. The overview card shows PV, house, battery and grid over 12/24/48 h with charge and brake phases shaded. With ◀ and ▶ or the date field you can look at earlier periods; older days without detailed values appear as hourly values from the long-term statistics. The same applies to the SOH/temperature trend of the battery card and the reserve/dark-doldrums history of the grid-charge card. The solar card does this day by day for the last 30 days, measured against the forecast of that time. Since 3.5.0 the log has its **own tab** ("Activity log", far right) with three **levels of detail**: level 1 *Results* (what happened, with the key figures), level 2 *Reasons* (plus the reason in words), level 3 *State data* (plus every variable and intermediate result that led to the decision, as `name = value`). Every variable is explained in [Appendix B](#13-appendix-b--variables-in-the-activity-log); in the card, tapping a name opens its explanation. The browser remembers the chosen level. Since 3.14.0 the tab shows periods from 12 h to 30 days and goes back 180 days with ◀ and the date field; the card loads older entries when needed. A **filter** shows only *Grid charging*, *Solar*, *System* or *Warnings*; the **search field** finds words in title, reason and variables (several words: all must occur; Esc clears the field). So every rule stays traceable.

### 4.7 Clock and battery health

- **Clock:** the inverter only knows clock times; its clock matters for the charge windows. The clock card shows the offset and offers *Sync inverter time*.
- **Battery health:** OK / warning / fault from the BMS fault words, plus state of charge, health (SOH), temperature and computed full cycles.

### 4.8 Forecast interface for own models

An outer control loop can supply a PV forecast and the dark-doldrums probability (15-minute series, up to 2 days, valid 36 h):

```yaml
action: ampere_modbus.set_forecast
data:
  start: "2026-12-28T00:00:00+01:00"
  step_minutes: 15
  pv_kw: [0, 0, 0.3, 1.2]
  dunkelflaute: [0.2, 0.2, 0.4, 0.7]
  source: "my model"
```

**Precedence of the PV forecast:** for the 24 h sum (target charging): external `set_forecast` (younger than 6 h) → own solar forecast (P50) → field *PV forecast sensor* → no PV. Predictive charging: own P25 → forecast interface → 7-day PV profile.

### 4.9 Battery shadow balance (information only)

**Result at a glance:** the daily balance card shows how much grid and PV energy the battery holds and where it goes – today, this month, this year. The row "battery into the grid" must stay at 0; otherwise a warning appears.

**Principle:** at every inverter poll (about every 15 s) only flows at the same time are assigned to each other, in the same order as the Abgrenzungsoption of the MiSpeL decision, but finer than its quarter hours:
- grid import is assigned to battery charging first: *charged from the grid* = min(import, charge); the rest of the charge is *charged from PV*.
- export is assigned to battery discharge first: *battery into the grid* = min(export, discharge); the rest of the discharge supplies the house.
- The rest of the export is *PV fed into the grid* = export − battery into the grid.
- The battery content is kept in two parts (grid, PV). Discharging takes from both in proportion (mixed storage); after each quarter hour both are scaled to the measured content (state of charge × capacity), so losses are shared in proportion.
- Example: battery charged full from the grid at night, PV surplus at noon. The battery neither charges nor discharges meanwhile, so *battery into the grid* stays at 0 – the export is PV only. The grid energy stays in the battery until the house uses it.
- In addition, this year's feed-in against the flat-rate limit of 500 kWh per kWp.

**Sensors:** *Battery grid share (shadow balance)* in % and six counters for the long-term statistics: *Battery charged from the grid*, *Battery charged from PV*, *House supplied with stored grid energy*, *House supplied with stored PV energy*, *PV fed into the grid*, *Battery fed into the grid*.

**Start and updates (since 3.9.1):** on the first start the balance is rebuilt once from the history Home Assistant has recorded for the integration's *Battery* and *Grid* power (default 10 days, at poll resolution). After that card and counters move at every poll; the running quarter hour is counted live. The origin of the battery content at the start of the history is unknown – it counts as PV. Without history (recorder off or entities excluded) the balance counts from the update on.

**Tolerance (since 3.9.4):** an inverter that regulates to zero grid draw overshoots briefly on load steps (e.g. when the kettle switches off): for a few seconds some battery energy goes into the grid. Simultaneous export and discharge up to **0.1 kW per poll** therefore counts as *of which within tolerance*, not as *battery into the grid*. The warning appears only if on one day more than **0.1 kWh** and at the same time more than **1 % of the discharge** went from the battery into the grid. All three values can be set in the options; they are own choices, not a standard. The card also shows how often and how long battery energy went into the grid that day – short single events point to overshoot, long ones to another cause. After a change of the deadband the balance is recounted once from the history.

**Legal frame (as of 31 Dec 2026, not legal advice):** the MiSpeL decision of the German Federal Network Agency (618-25-02 of 1 Oct 2026, in force since 21 Oct 2026) allows mixed-charged batteries with the Abgrenzungsoption or the Pauschaloption. Both apply only in direct marketing, not with a fixed feed-in tariff; billing needs calibrated, legally compliant meters; until 30 Sep 2027 the grid and metering operators must agree; the Pauschaloption starts only after EU state-aid approval. The shadow balance replaces none of these measurements – it makes the quantities visible.

**Battery never into the grid:** the integration contains no settings that could discharge the battery into the grid. As app mode it writes only self-use, time mode and backup; if the inverter reports another mode, grid charging does not start.

---

### 4.10 Signal analysis (forecast against actual)

**What for:** the *Signal analysis* page of the dashboard shows per system how good the forecasts are and how they improve with learning: solar, house consumption, electricity price, battery and grid, solar shift and balance.

**What is stored (signal archive):**
- per quarter hour the **actual value** (mean of the minute values): PV, house, battery (+ charging), grid (+ import), state of charge, tariff price, grid share in the battery;
- the **forecast** as it stood **24 h, 6 h and 1 h before** this quarter hour: PV (with the 10–90 % range at 24 h), house consumption, price (with range), state of charge, planned grid charging;
- the **states**: grid charging (waiting, planned, charging, holding …), learned correction, quality and use of the price estimate, level correction, automatic target, reserve, caution, solar shift, day type, absence.
- 180 days; after that the oldest day is deleted. On first start the integration fills in the actual values once from the HA statistics (5-minute values of the last days, hourly before). Forecasts of the past do not exist: the comparison fills from the update on.

**Use:** period 1, 3, 7 or 30 days; ◀ ▶, the date field or swiping across a chart move the window between *now − 180 days* and *now + the longest forecast horizon*; *Now* jumps back. "Now" is always a red vertical line; to its right a wide, pale line shows the current forecast. The leads 24 h, 6 h and 1 h can be shown or hidden (long dashes, short dashes, dots). Tapping shows the values of that quarter hour.

**Reading the learning:** below each chart the **mean error** and the **bias** (forecast minus actual) per lead in the visible period. If the error falls over the weeks, the system is learning; a bias shows a systematic error (e.g. price level). The status bars below show when which component acted, for example from when the learned correction is active.

## 5. All settings and their effect

### 5.1 Integration options (Configure)

The options open as a menu with three parts; each is saved on its own.

**Connection, plant and grid charging**

| Setting | Effect | Default |
|---|---|---|
| Name | device name and prefix of the entity names | SAJ H2 |
| IP address, Modbus TCP port, unit ID | connection to the inverter | –, 502, 2 |
| Polling interval | seconds between two polls; shorter = faster but more load | 15 s |
| Battery nominal capacity | used when the inverter reports no capacity | 16 kWh |
| Inverter nominal power | converts the percent power limits to kW | 6 kW |
| PV nominal power | basis of the solar shift feed-in limit and start value of the solar forecast | 8 kW |
| Read all registers | extended register table, staggered and KiwiGrid-safe | on |
| **Allow writing** | operation registers may be written; without it everything only plans | **off** |
| Expert mode | device settings (battery wake-up, restart, clearing the fault history) writable – only after entering the expert password in the "Expert" dashboard (15 min); you set the password when you switch it on (at least 8 characters, only a hash is stored) The password stays stored when you switch it off; it can be changed only with the current one (option *Change expert password*). Forgotten: remove the integration and set it up again. | off |
| **Writes only by administrators** | users without admin rights can see everything but cannot change anything that writes to the inverter; automations are not affected | **on** |
| Tibber home | nickname of the home (empty = first) | – |
| PV forecast sensor | fallback for the 24 h PV sum when no series is there | – |
| Absence calendar | events mark absence | – |
| Higher-demand calendar | events mark times with more consumption (parties, preparation) | – |
| PV feed-in limit, base load, flexible load, max storage charge power, clipping safety reserve | stored, no effect yet (for later control features) | – |

All power values in the options are entered in kW.

Both calendars are **optional**. Without a calendar, with an emptied field, or when a linked calendar is missing, everything runs as normal: there is then no absence and no higher demand, and the daily balance card shows “Calendar … not found”. Emptying the field in the options removes the link.

**Solar forecast**

| Setting | Effect | Default |
|---|---|---|
| Own solar forecast on | starts requests, learning and hand-over | on (suggested in the step) |
| Module tilt | 0 = flat, 90 = vertical | 35° |
| Module azimuth | 0 = south, −90 = east, 90 = west | 0° |
| Open-Meteo, Forecast.Solar | sources without account | both on |
| Learned correction of the forecast | neural network, used only when it demonstrably lowers the error (see 4.5) | on |
| Enter the forecast in the field *PV forecast sensor* | enters the own sensor as fallback | on if the field is empty |

Changing tilt, azimuth or PV nominal power resets what the solar forecast has learned; Solcast is kept.

**Add Solcast:** create a free hobbyist account, enter the rooftop in the Solcast toolkit, paste the API key. The key is checked at once; then you choose the rooftop. An empty key removes Solcast.

### 5.2 Entities you operate

**Grid charging**

| Entity | Effect | Range, default | In the log |
|---|---|---|---|
| Grid charging mode | off · price limit · automatic | off | [`mode`](#v-mode) |
| Grid charging control | writes the plan to charge window 7 | off | – |
| Grid charging predictive | forecast the state of charge instead of filling the gap to the target | off | – |
| Grid charging price limit | threshold in mode *Price limit* | −20 … 100 ct/kWh, 22 | [`threshold`](#v-threshold) |
| Grid charging target state of charge | upper limit of grid charging | 10 … 100 %, 80 | [`target_soc`](#v-target_soc), [`max`](#v-max) |
| Grid charging power maximum | upper limit of the power in the charge window (with *Adapt power* per interval below it) | 0.5 … 20 kW, 3 | [`kw`](#v-kw), [`pct`](#v-pct) |
| Grid charging adapt power | full power in the cheapest interval, equally priced ones share the power (at least 20 % of the rated power) | on | [`kw`](#v-kw), [`pct`](#v-pct) |
| Grid charging minimum spread | advantage an interval must bring at least | 0 … 30 ct/kWh, 5 | [`threshold`](#v-threshold) |
| Grid charging efficiency | losses when charging and discharging | 60 … 100 %, 90 | [`threshold`](#v-threshold) |
| Grid charging PV credit | share of the PV forecast that lowers the target | 0 … 100 %, 50 | [`target_soc`](#v-target_soc), [`pv_kwh`](#v-pv_kwh) |
| Grid charging price surcharge | fixed surcharge on every Tibber price | −20 … 40 ct/kWh, 0 | [`price`](#v-price) |
| Grid charging consumption margin | safety margin on the learned load | 0 … 50 %, 10 | [`margin_pct`](#v-margin_pct) |
| Grid charging target automatic | target from the forecast; *target state of charge* becomes the maximum (predictive only) | off | [`frm`](#v-frm), [`to`](#v-to), [`case`](#v-case) |
| Grid charging learn caution | adjusts consumption margin and PV forecast after mis-charges and shortfalls | on | [`caution`](#v-caution), [`why`](#v-why), [`mis_kwh`](#v-mis_kwh) |
| Grid charging feed-in tariff | cost criterion for the automatic target (0 = off) | 0 … 50 ct/kWh, 0 | [`feedin_ct`](#v-feedin_ct), [`cost_eur`](#v-cost_eur) |
| Grid charging fill reserve | charges a raised reserve from the grid, whatever the price | on | [`window`](#v-window) |
| Grid charging reserve reached within | time from raising the reserve | 1 … 48 h, 12 | – |
| Grid charging reserve price cap | no reserve charging above this price (0 = no cap) | 0 … 100 ct/kWh, 0 | – |
| Grid charging hold in cheap hours | keeps the charge in cheap intervals if it pays off (predictive only) | on | [`window`](#v-window) |
| Price forecast from the internet | fetches spot prices and weather for the own price forecast; off = own prices only | on | – |
| Use price forecast in the plan | values the hours after the known prices at the cautious estimate (only with proven quality) | off | – |

**Solar shift**

| Entity | Effect | Range, default | In the log |
|---|---|---|---|
| Solar shift mode | off · automatic | off | [`shift`](#v-shift), [`day_type`](#v-day_type) |
| Solar shift control | writes the brake to 0x364D | off | – |
| Solar shift brake power | charge power during the brake | 0.2 … 6 kW, 1 | [`kw`](#v-kw), [`pct`](#v-pct) |
| Solar shift latest release | time after which it never brakes | 11 … 16 h, 14 | [`release_at`](#v-release_at) |
| Solar shift feed-in limit | release when export reaches this share of the PV nominal power | 30 … 100 %, 60 | [`reason`](#v-reason) |
| Reset solar shift learning | clears offset and history | button | [`how`](#v-how) |

**Backup reserve and daily balance**

| Entity | Effect | Range, default | In the log |
|---|---|---|---|
| Backup reserve automatic | on = calculated preview, off = the value by hand is written | on | – |
| Backup mode | app mode Backup (0x3647 = 2) on/off | off | [`mode`](#v-mode) |
| Backup mode reserve | reserve in backup mode (0x3651) | 10 … 100 % | [`soc`](#v-soc) |
| Backup reserve manual | on-grid discharge limit in % | 5 … 95 % | [`target`](#v-target), [`actual`](#v-actual) |
| Dark-doldrums threshold | from this probability the preview raises the reserve | 0 … 100 %, 50 | – |
| Re-learn daily balance | discard all learned days and evaluate again | button | [`how`](#v-how) |
| Sync inverter time · Read inverter time | set or read the inverter clock | buttons | – |

**Main sensors:** grid charging plan · solar charge shifting · daily balance · night need · backup reserve · backup energy available · backup reserve not confirmed · PV forecast 24 h · dark-doldrums probability · solar forecast 24 h · effective peak power · activity log · battery health · inverter clock offset · four flow sensors (PV, battery, grid, house).

### 5.3 Registers and protective rules

- **op** – operation registers (windows, limits, app mode): writable with *Allow writing*.
- **expert** – device settings: only in expert mode and only after entering the expert password; the unlock lasts 15 min, a restart locks again; after 5 wrong attempts a 15 min pause. Automations cannot unlock expert mode.
- **Plausibility:** if the inverter reports a value outside the documented range for an expert setting, this device most likely does not use the register; it is then not written.
- **Read only – battery limits:** charge and cut-off voltages, low-voltage warning, high-voltage protection, charge and discharge current limits, capacity, float and equalize voltage (0x3652–0x3659, 0x3664/0x3665). The SAJ protocol lists them for lead-acid, but the SAJ app uses them for high-voltage lithium batteries too. They belong to the BMS and the installer and are only shown; change them only in the SAJ app.
- **Read only – off-grid:** 0x3668–0x366A are shown as raw values. The protocol does not describe 0/1; some devices report 0 V and 0 Hz although backup (UPS) is on in the app. Backup is switched in the SAJ app.
- **Not included – PV/MPPT:** PV start and cut-off voltage, MPPT voltage range and scan interval (0x3678–0x367C) belong to the PV string design and the installer and are not part of the integration.
- **Grid operator rules** (op, with confirmation): max. grid draw 0x364F (dimming under § 14a EnWG), max. feed-in 0x3650 and feed-in limit 0x365A–0x365C (§ 9 EEG or grid connection agreement). They stay adjustable, but the value must match the agreement with the grid operator. When a person changes the value, a warning comes first; it is written only when the same value is set again within 2 min. Every change is in the activity log and in a notification.
- **locked** – never written (communication, protection, grid code, firmware).
- Protective rules: charge limit 0x3646 > on-grid discharge limit 0x3644 + 5 and 0x3644 > off-grid limit 0x3645 + 5.
- Every write is range-checked, uses read-modify-write for shared registers and is read back.
- Quick changes of the same value (for example a slider moved twice in a row) are not lost: while a write runs, only the newest value is written right after it. While a value is being written it never counts as "changed by another system".

---

## 6. Learning progress

Every learning part shows a bar with percent and amount in its card. 100 % means the part has the amount of data it is designed for; it keeps learning afterwards.

| Learner | Card | full at | usable from |
|---|---|---|---|
| Day type | daily balance | 7 days | 3 days |
| Hourly consumption profile | daily balance, grid charging | 14 days at home | 3 days |
| Hourly PV profile | daily balance, grid charging | 7 days | 3 days |
| Daily load (reserve, fallback without night need; mean of the last 7 days) | grid charging | 14 days | 1 day (before: monthly mean) |
| Release time | solar shift | 14 days | at once (offset 0) |
| Error and factor per source | solar forecast | 300 values per lead class | at once (start values) |
| Effective peak power | solar forecast | 200 values | at once (nominal power) |
| Residual analysis | solar forecast | 30 days | hints per group from 30 values |
| Learned correction | solar forecast | 60 days (each with at least 8 quarter hours) | from 60 days, only with at least 3 % less error |
| Shading map | solar forecast | all sun positions of the year (about 160 at 51° N) | per position from 5 values |
| Ageing (drift) | solar forecast | 365 days | after one year |
| Higher demand (calendar) | daily balance, grid charging | 24 hours in higher-demand events | at once (start value 1.3) |

One value is one quarter hour with daylight; in winter about 25–35 come together per day, in summer more. The peak power only counts quarters with ≥ 150 W/m² irradiance, far fewer in winter.

---

## 7. Cards and dashboard

**Dashboard "PV system".** The integration creates it on the first start and adds it to the sidebar. Two options under *Configure*:
- **Create dashboard "PV system" in the sidebar automatically** (on): off takes it out of the sidebar; the layout stays saved.
- **Show that dashboard to administrators only** (off). With several systems it applies as soon as one has it on.

**Tab "Activity log".** The far-right tab of the "PV system" dashboard holds the activity log with its three levels of detail (see 4.6). The overview no longer lists the events.

**Dashboard "Wall display"** (`/saj-wall`). For small wall displays such as the Shelly Wall Display: five pages (Now, Battery, Grid charging, Forecast, Control), each exactly one screen, large figures and buttons, no scrolling; the bar at the bottom switches pages. The integration creates it like the "PV system" dashboard.

**Dashboard "Expert"** (`/saj-expert`). Administrators only, and only while expert mode is on. The card lists all device settings with register, current value and description. They can be changed only after entering the expert password; after 15 min or with **Lock** that ends. Without the card, use the actions `ampere_modbus.unlock_expert` and `ampere_modbus.lock_expert` (administrators only). Below it, the section **"Read only – battery limits and off-grid"** shows the values from 5.3; they are visible before unlocking too and cannot be changed there.

**Readability.** All cards use a type scale after Apple's text styles: body 16 px, secondary 15 px, axes, legends and notes 13 px (nothing smaller), titles 20 px, key figures 22 px. Labels in charts have a rim in the card colour, so no line runs through text. The house picture uses almost the whole width and has larger print.

If you change the dashboard yourself (move cards, add tabs), it stays that way, also after updates. As long as you change nothing, an update brings the new layout. The action **Rebuild dashboard** (`ampere_modbus.rebuild_dashboard`, administrators only) sets it back to the layout of the installed version on purpose. It does not appear in the list under Settings → Dashboards, because the integration manages it. If you pasted the dashboard by hand earlier, delete the old one or switch the option off.

| Card | Content |
|---|---|
| `saj-house-card` | whole system as a picture: house with PV, battery, meter and Home Assistant, live values, energy lines move in the direction of the flow, battery fill level, bright PV modules by power, status rings on inverter and battery, state of grid (grid-connected/island mode) and internet, sun and moon (with phase) move across the sky, tap opens the details |
| `saj-overview-card` | what the battery does now and why, power over time, totals, events |
| `saj-grid-charge-card` | prices, thresholds, plan (blue = charging for price, orange = charging for the reserve, teal = holding), state-of-charge forecast, backup reserve with switch and feedback, learning progress |
| `saj-shift-card` | daily decision, brake, release, history, learning progress |
| `saj-solar-card` | meta forecast, sources with status light, forecast against measurement, accuracy, plant, learning progress |
| `saj-wall-card` | one page of the wall display (option `page`: jetzt, speicher, netzladen, prognose, steuern) |
| `saj-expert-card` | device settings behind the expert password (unlock, write values, lock) |
| `saj-balance-card` | daily balances, night need, surplus, day type, learning progress, battery shadow balance |
| `saj-battery-card` | battery health, SOH, temperature, cycles |
| `saj-clock-card` | inverter clock and offset |

Every card finds its sensor itself and follows the language of your profile. The **?** button at the top right opens this guide at the matching section.

---

## 8. Safety and running alongside other systems

- **Battery never into the grid:** the integration contains no settings for discharging into the grid (see 4.9). The shadow balance keeps checking that the battery does not feed the grid.
- **Expert password:** device settings are writable only after entering the password, grid operator rules (§ 14a EnWG, § 9 EEG) only with confirmation (see 5.3). The password is never stored in plain text, and there is no way around it – not for administrators or automations either.
- **Writing is off by default.** Switch off the KiwiGrid/EKD HEMS before switching on a control, otherwise both systems overwrite each other.
- **Only administrators write** (option, default on): registers, grid charging, solar shift, reserve and `set_forecast` refuse changes by users without admin rights; automations and scripts without a user stay allowed. Every write names the user in the log.
- **No write storms**: after an error grid charging, solar shift and reserve wait 5 min, then twice as long up to 2 h; a broken SOC rule is only retried after a change. A write budget of at most 20 writes per register per hour and 150 per day applies on top. Restoring (charge window off, original mode and charge power) is never blocked by the budget.
- **Restart and reload**: stop, unload and reload wait for a running step and then restore (brake, charge window).
- **Answers of the forecast providers** are checked for size and plausibility; a late Modbus answer is never taken as the answer to the next request.
- The integration detects changes by others for grid charging and switches that control off; the manual reserve writes again at most every 10 min. The solar shift only checks 0x364D before braking (if it is already lower, it does not brake that day).
- When Home Assistant stops, grid charging and the solar shift restore what they changed; the manual reserve keeps its value on purpose. Charge and hold windows apply to today's weekday only and end in the inverter at the written time, even if Home Assistant fails. Mask and app mode then stay set; if Home Assistant stays down longer, the window applies again on the same weekday next week. On the next start the integration restores them.
- **Network:** Modbus TCP has no login. Put the inverter in its own network segment and never expose port 502 to the internet.
- **Privacy:** the Home Assistant location only goes to the forecast providers; the Solcast key stays in the options.

---

## 9. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Card: "Custom element doesn't exist" | old frontend cache: reload the browser, reset the cache in the app |
| Card: "No … sensor found" | entity disabled or function off; enable it |
| "Writing is disabled in the integration options" | *Configure* → *Allow writing* |
| "Inverter clock is off by …" | *Sync inverter time* |
| "Another system overwrote the settings" | switch off the other HEMS or app |
| Solar forecast source red | provider not reachable or key wrong; the error text is shown next to the source |
| Solar forecast shows nothing | switch the forecast on in the options and choose a source |
| Daily balance stays at "learning" | needs the recorder and 3 complete days |
| Backup reserve not written | protective rule broken (the message names the limits) or writing off |
| A raised reserve is not charged | mode *Off*, switch *Grid charging fill reserve* or *Grid charging control* off, price cap too low, less than 3 % missing, or the reserve was already this high before the update (only a new raise starts the deadline) |
| The battery never holds | predictive mode only; it holds only for a gain of at least 5 ct, i.e. when dearer hours follow and the battery would not last otherwise |
| Higher demand has no effect | calendar linked in the options? effect only in predictive mode and only during the event (the 2 h only decide whether the day stays out of the normal profile) |

Detailed logs: in `configuration.yaml` under `logger:` add `custom_components.ampere_modbus: debug`.

---

## 10. Outlook

Planned (see [dev_strategy.md](../../dev_strategy.md)):
- Automatic backup reserve that sets 0x3644 itself from dark doldrums and night need.
- Residual-error analysis of the solar forecast with hints on systematic errors; a neural network after about 60 days of data (with its own learning progress).
- Own day-ahead price forecast beyond the known Tibber prices (up to about +48 h), based on wind, solar and load forecasts. This lets the plan see expensive hours earlier.
- EEBUS interface to the control box: the integration receives the power limits of the grid operator (consumption under § 14a EnWG, feed-in under § 9 EEG) with heartbeat and failsafe and caps grid charging and feed-in accordingly. Pairing in the setup wizard.
- Controllable consumers under § 14a EnWG and mixed-storage billing (MiSpeL) to replace the EKD HEMS.
- Full independence from the original code: write the connection handling anew, after the runtime test of 3.0.0.
- Refine the wall display further (pages, operation on the Shelly Wall Display).
- More languages: Dutch first, then Italian and Spanish.

---

## 11. Terms

| Term | Meaning |
|---|---|
| SOC | state of charge of the battery in % |
| On-grid discharge limit | state of charge down to which the battery discharges while the grid is there (0x3644) |
| Off-grid limit | state of charge down to which the battery discharges in a power cut (0x3645) |
| P10 / P25 / P50 / P90 | forecast values not exceeded with 10 / 25 / 50 / 90 % probability |
| Clear-sky energy | PV energy under a cloudless sky; the yardstick for errors |
| Dark doldrums | a period with little sun and wind |
| Lead class | distance between forecast and target time: 0–6 h, 6–24 h, 24–48 h |
| Fill the reserve | grid charging up to a raised reserve, whatever the price, by the deadline |
| Hold | the battery does not discharge, the house runs on the grid (charge window at 1 % power) |
| Higher demand | a time with more consumption (party, preparation), from its own calendar |

---

## 12. Appendix A – Field tests (open tests)

Status 29 Dec 2026, valid from version 2.4.0b1. These tests can only be done on the real plant. They show whether each concept works on the inverter as designed. The simulator and unit tests have passed.

**How to report a result:** test ID, “passed” or “failed”, the time, and for any deviation a screenshot of the card or the activity log.

**Preparation for all tests:**
- *Allow writing* on, *Grid charging control* on, KiwiGrid/EKD HEMS off.
- Grid charging card and overview card open in the dashboard.
- The registers are under Parameters: *Charge slots enable mask* (0x3604), *App mode* (0x3647), *Mode outside time slots* (0x365F), *On-grid discharge limit* (0x3644), *Battery charge power limit* (0x364D).

### 12.1 Overview

| ID | Test | Priority | Status |
|---|---|---|---|
| FT-01 | Operation after the update to 2.4.0b1 or later | high | open |
| FT-02 | Writes only by administrators | medium | open |
| FT-03 | Inverter clock | low | open |
| FT-04 | Grid charging: set and restore the window | high | open |
| FT-05 | Grid charging: end at the target state of charge | high | open |
| FT-06 | Grid charging: Home Assistant restart inside the window | high | open |
| FT-07 | Grid charging: another system overwrites | medium | open |
| FT-08 | Predictive: forecast against reality | medium | open |
| FT-09 | Write the reserve by hand and confirm it | high | open |
| FT-10 | Fill the reserve: find and start the window | high | partly passed (window found, 29 Dec) |
| FT-11 | Fill the reserve: stop at the reached reserve | high | open |
| FT-12 | Reserve: no discharge below it, recharge from 3 % | high | open |
| FT-13 | Fill the reserve: deadline and price cap | medium | open |
| FT-14 | Fill the reserve: switching off ends the window | medium | open |
| FT-15 | Read app mode and backup reserve 0x3651 | medium | open |
| FT-16 | Hold: no discharge in the 1 % window | high | open |
| FT-17 | Hold: PV surplus while holding | medium | open |
| FT-18 | Hold: switching off ends the window | medium | open |
| FT-19 | Solar shift: reference of the 0x364D percentage | high | open |
| FT-20 | Solar shift: release and restart | medium | open |
| FT-21 | Absence applies only to the event time | medium | open |
| FT-22 | Higher-demand calendar: forecast and learning | medium | open |
| FT-23 | Learning progress after a restart | medium | open |
| FT-24 | Solar forecast: sources, measurement, weights | medium | open |
| FT-25 | Detect island mode (safe procedure only) | low | open |
| FT-26 | Whole-system card: values and flow direction | medium | open |
| FT-27 | Dashboard "PV system" is created automatically | high | open |

### 12.2 Basics

**FT-01 Operation after the update to 2.4.0b1 or later**
- Goal: the update lost nothing.
- Steps:
  1. Install the update and restart Home Assistant.
  2. After 5 min, look at the cards, the activity log and the log.
- Expected:
  - All cards show values, learning progress as before, no `ampere_modbus` error in the log.
  - New entities: the switches *Grid charging fill reserve* and *Grid charging hold in cheap hours*, and the numbers *Grid charging reserve reached within* and *Grid charging reserve price cap*.
- Where to look: Settings → Devices & services → device; Settings → System → Logs.

**FT-02 Writes only by administrators**
- Goal: a user without admin rights cannot write to the inverter; automations can.
- Precondition: a test user without admin rights; the option *Writes only by administrators* is on.
- Steps:
  1. Log in as the test user and move *Grid charging target state of charge*.
  2. As admin, create an automation that sets the same value, and trigger it.
- Expected:
  - Step 1 is refused with “Only administrators may …” and the value stays.
  - Step 2 works.
- Where to look: message in the UI, value of the entity.

**FT-03 Inverter clock**
- Goal: charge windows use the right clock.
- Steps: open the clock card; if it is off by more than 1 min, press *Sync inverter time*.
- Expected: after syncing, the offset is below 10 s.
- Where to look: clock card.

### 12.3 Grid charging

**FT-04 Grid charging: set and restore the window**
- Goal: charge window 7 is written correctly and fully restored at the end.
- Precondition: mode *Price limit*, with the limit just above the next cheap interval. Write down 0x3604, 0x3647 and 0x365F before you start.
- Steps: wait for the start of the planned block, then for its end.
- Expected:
  - At the start: bit 6 set in 0x3604, 0x3647 = 1 (time of use), 0x365F = 1, and the battery charges at the set power (± 10 %).
  - At the end: bit 6 cleared, and 0x3647 and 0x365F back to the values you wrote down.
  - The log shows “started” and “ended” with a reason.
- Where to look: Parameters, overview card (battery power), activity log.

**FT-05 Grid charging: end at the target state of charge**
- Goal: the window ends as soon as the target is reached, before its planned end, also in predictive mode.
- Precondition: the target state of charge is about 10 % above the current state, the block is longer than needed, and *Grid charging PV credit* is 0 (otherwise a lower target applies).
- Steps: let it charge until the target is reached. Do this once with and once without *Grid charging predictive*.
- Expected: a few minutes after the target is reached, the window ends and the registers are restored. The card shows “Target reached”; in predictive mode it may also show “Lasts” or “Holding” if a hold is planned afterwards.
- Where to look: grid charging card, activity log (end with the plan text “Battery has reached the target of … % …”).

**FT-06 Grid charging: Home Assistant restart inside the window**
- Goal: a restart leaves no setting behind.
- Steps: restart Home Assistant while a charge window is running.
- Expected:
  - On stop, bit 6, 0x3647 and 0x365F are restored.
  - After the start, the plan sets the window again if it still applies.
- Where to look: Parameters right after the restart; the log shows the end with “Home Assistant is stopping”.

**FT-07 Grid charging: another system overwrites**
- Goal: outside changes are detected and the control steps back.
- Steps: while a window is running, set the entity *App mode* (0x3647) to 0 by hand.
- Expected: within a minute the card says “Another system overwrote …” and *Grid charging control* goes off.
- Where to look: grid charging card, activity log.

**FT-08 Predictive: forecast against reality**
- Goal: the state-of-charge forecast is useful.
- Steps: at 20:00, save a screenshot of the forecast curve. At 07:00 the next morning, note the real state of charge.
- Expected: at 07:00 the difference is below 10 percentage points. If it is larger, please report it, and say whether the evening was unusual (guests, sauna, EV).
- Where to look: grid charging card (state-of-charge forecast), overview card.

### 12.4 Reserve

**FT-09 Write the reserve by hand and confirm it**
- Goal: 0x3644 is written and confirmed by the inverter.
- Steps: switch *Backup reserve automatic* off, set *Backup reserve manual* to a new value, then change it again soon after.
- Expected:
  - Within 1 min the feedback shows ✓ with a time, for the last value you chose.
  - No “another system” message appears.
- Where to look: grid charging card, inverter feedback section.

**FT-10 Fill the reserve: find and start the window**
- Goal: after you raise the reserve, the battery charges the missing energy by the deadline, whatever the price.
- Precondition: mode *Price limit* or *Automatic*; *Grid charging fill reserve* on.
- Steps: raise the reserve to about 15 % above the current state of charge, and wait for the orange block to start.
- Expected:
  - At once: the card shows “Reserve … %: … kWh missing, charged by …”, and orange intervals.
  - At the start of the block: charge window 7 is active and the battery charges.
- Status: window found on 29 Dec. The start on the inverter is still open.
- Where to look: grid charging card, Parameters, overview card.

**FT-11 Fill the reserve: stop at the reached reserve**
- Goal: the reserve window ends as soon as the reserve is reached.
- Steps: let FT-10 run until the state of charge reaches the reserve.
- Expected:
  - Within 2 min the window ends, even before its planned end.
  - The registers are restored, and the log shows “ended”.
  - Exception: an interval that also pays off for price keeps charging up to the target; the card then shows it in blue.
- Where to look: grid charging card, activity log.

**FT-12 Reserve: no discharge below it, recharge from 3 %**
- Goal: the battery does not discharge below the reserve, and there is no constant recharging.
- Steps: after FT-11, watch one evening and one night.
- Expected:
  - The state of charge does not fall below the reserve. A small drop from self-consumption of about 1–2 % at most is fine.
  - A new reserve window appears only once at least 3 % are missing.
- Where to look: overview card (state of charge over 24 h), activity log.

**FT-13 Fill the reserve: deadline and price cap**
- Goal: the deadline and the price cap work.
- Steps:
  1. Set *Grid charging reserve reached within* to 2 h and raise the reserve.
  2. Then set *Grid charging reserve price cap* below the lowest known price and raise the reserve again.
- Expected:
  - Step 1: all blocks start within the next 2 h (the last one may end a little later).
  - Step 2: no block, and the card says “… no interval … below the price cap …”.
  - Afterwards, set both values back (12 h, 0).
- Where to look: grid charging card.

**FT-14 Fill the reserve: switching off ends the window**
- Goal: switching *Grid charging fill reserve* off ends a running reserve window.
- Steps: switch it off while an orange block is running.
- Expected: within 2 min the window has ended and the registers are restored.
- Where to look: grid charging card, activity log.

**FT-15 Read app mode and backup reserve 0x3651**
- Goal: the feedback shows the real app mode. This tells us whether 0x4022 behaves as the protocol says.
- Precondition: no charge or hold window is active (otherwise grid charging reports “another system”).
- Steps: set the entity *App mode* (0x3647) to *Backup* for a moment, then set it back after at least 12 min (the hint needs more than 6 min without change, and 0x4022 is read every 5 min). Note: in Backup mode the battery charges from the grid at once.
- Expected:
  - The feedback shows app mode Backup and the value of 0x3651.
  - If the active app mode differs from 0x3647, a hint appears. Afterwards everything is as before.
- Where to look: grid charging card, feedback section.

### 12.5 Hold in cheap hours

**FT-16 Hold: no discharge in the 1 % window**
- Goal: in the hold window (charge window 7 at 1 % power) the SAJ does not discharge, and the house runs on the grid.
- Precondition: mode *Price limit* or *Automatic*, *Grid charging predictive* on and *Grid charging hold in cheap hours* on. A day when power is cheap now and clearly dearer later, and the battery would otherwise run empty before the dear hours.
- Steps: wait until the card shows “Holding the charge until …”, then watch for 30 min.
- Expected:
  - Charge window 7 is active at 1 %.
  - Battery power is close to 0; at most a small charge of about 1 % of the rated power.
  - The house load comes from the grid, and the state of charge stays constant.
- Where to look: overview card (battery and grid power), Parameters.

**FT-17 Hold: PV surplus while holding**
- Goal: find out where PV surplus goes during a hold window: into the battery or to the grid.
- Precondition: as FT-16, but in daytime with sun. You can also create a short hold window by hand under Parameters: window 7, 1 %.
- Expected: this is open; the plan assumes “to the grid” to stay on the safe side. Please report battery power, feed-in and PV power.
- Where to look: overview card.

**FT-18 Hold: switching off ends the window**
- Goal: switching *Grid charging hold in cheap hours* or *Grid charging predictive* off ends a running hold window.
- Steps: switch one of them off while holding.
- Expected: within 2 min the window has ended and the registers are restored.
- Where to look: grid charging card, activity log.

### 12.6 Solar shift

**FT-19 Solar shift: reference of the 0x364D percentage**
- Goal: find out which rated value the percentage of 0x364D refers to.
- Precondition: a sunny morning with day type *Surplus*; *Solar shift control* on; brake power 1 kW.
- Steps: while the brake is active, read the battery charge power for 10 min.
- Expected: charge power is about 1 kW (± 0.2 kW). If not, report the measured power and the value of 0x364D.
- Where to look: solar shift card, overview card.

**FT-20 Solar shift: release and restart**
- Goal: release, restore and restart work.
- Steps:
  1. Wait for the release at the planned time.
  2. On another day, restart Home Assistant while the brake is active.
- Expected:
  - Step 1: at the release time, 0x364D is back at the saved value.
  - Step 2: on stop, 0x364D is restored; after the start, the shift brakes again if that still fits.
- Where to look: solar shift card, activity log.

### 12.7 Calendars and learning

**FT-21 Absence applies only to the event time**
- Goal: an absence from tomorrow does not change today's forecast.
- Precondition: absence calendar linked; *Grid charging predictive* on; at least 2 absence days learned (otherwise there is no absence profile yet and the curve does not change).
- Steps: create an event from 08:00 tomorrow, and look at the state-of-charge forecast after 1 h.
- Expected: the curve is unchanged until 08:00 tomorrow and falls more slowly from then on.
- Where to look: grid charging card (state-of-charge forecast).

**FT-22 Higher-demand calendar: forecast and learning**
- Goal: higher demand affects the forecast and is learned.
- Precondition: calendar “Higher demand” linked in the options.
- Steps:
  1. Enter an event for a real party or its preparation, at least 2 h long.
  2. Look at the state-of-charge forecast before the event.
  3. Check the learning progress the day after.
- Expected:
  - Step 2: during the event the curve falls faster, by +30 % at the start.
  - Step 3: the learning bar *Higher demand (calendar)* shows the hours of the event, and the factor (`extra_factor`) is plausible, between 0.8 and 4.
- Where to look: grid charging card, daily balance card (learning progress, counts the hours of all events up to 24 h); the factor is the attribute `extra_factor` of the sensor *Daily balance* (Developer tools → States).

**FT-23 Learning progress after a restart**
- Goal: no learning progress is lost.
- Steps: take a screenshot of all learning bars, restart Home Assistant, and compare again after 5 min.
- Expected: every bar is at least as far as before.
- Where to look: all cards with learning progress.

### 12.8 Solar forecast

**FT-24 Solar forecast: sources, measurement, weights**
- Goal: the sources run, and the meta forecast gets better over time.
- Steps: take a screenshot of the solar forecast card after 3 days and after 14 days.
- Expected:
  - All configured sources are green or yellow.
  - On clear days the day-ahead forecast is within 20 % of the measurement.
  - After 14 days the sources have different weights.
- Where to look: solar forecast card.

### 12.9 Whole-system card

**FT-26 Whole-system card: values and flow direction**
- Goal: the card shows the right values, and the energy lines move in the right direction.
- Precondition: card `custom:saj-house-card` on the dashboard (overview tab).
- Steps: look at it at three times: in daytime with sun, in the evening while discharging, and during grid charging.
- Expected:
  - PV, state of charge, battery, meter and house load match the overview card.
  - The lines move from the PV to the inverter, towards the battery while charging and away from it while discharging.
  - When exporting, the grid line moves towards the pylon; when importing, towards the house. Lines without flow are faded.
  - Tapping a device opens its details.
  - The fill level in the battery symbol matches the state of charge (green, amber below 30 %, red below 15 %).
  - The share of bright PV modules is about PV power ÷ installed power (with 8 kWp and 4 kW about half).
  - The ring on the inverter is green on grid, blue in island mode, red on a fault, amber otherwise; the ring on the battery follows the battery health.
  - The house connection shows "grid-connected". Without Tibber prices the internet line turns red and the label shows "Tibber: no prices".
  - The sun rises on the left, stands at the top at noon and sets on the right, in line with sunrise and sunset at your location. When the moon is above the horizon it is shown with its current phase (waxing = lit on the right). At night stars appear.
- Where to look: whole-system card, overview card, a moon calendar (e.g. a weather app).

**FT-27 Dashboard "PV system" is created automatically**
- Goal: the dashboard comes by itself, and your own changes are kept.
- Steps:
  1. Install the update and restart Home Assistant.
  2. Open "PV system" in the sidebar.
  3. Change something small (e.g. move a card), save, restart Home Assistant.
  4. Optional: under *Configure* switch on "Show that dashboard to administrators only" and check with a user without admin rights.
- Expected:
  - "PV system" is in the sidebar, with five tabs and the whole-system card first.
  - The change from step 3 is still there after the restart.
  - With "administrators only" a normal user does not see the dashboard.
  - The action "Rebuild dashboard" (Developer tools → Actions) brings back the shipped layout.
- Where to look: sidebar, log (entries "Dashboard saj-pv …").

### 12.10 Backup power (optional)

**FT-25 Detect island mode**
- Goal: a grid outage is detected and logged.
- **Safety:** test only with a safe procedure, for example the next planned outage or a test by the electrician. Do not work on the house connection yourself.
- Expected:
  - The log shows “Power cut – off-grid operation” and then “Grid back” with its duration.
  - The overview card marks the time, and the available backup energy matches the state of charge.
  - In the whole-system card the house connection shows "island mode", the inverter ring is blue and the grid line is grey ("grid disconnected").
- Where to look: activity log, overview card, grid charging card.

---

## 13. Appendix B – Variables in the activity log

This list explains every variable that level 3 of the activity log shows as `name = value`. In the activity log card each name links to its row here; in the guide you can find it with the browser's search. The tables in [2.2](#22-architecture-with-inputs-and-outputs) and [5.2](#52-entities-you-operate) name in the column *In the log* which variables belong to a quantity or setting. Values that are empty are left out of the log.

<!-- log-variables:begin (generated by tools/build_docs.py from tools/log_variables.py) -->
| Variable | Unit | Meaning | Event |
|---|---|---|---|
| `actual` | % | actual on-grid discharge limit 0x3644, read from the inverter | Backup reserve written / differs |
| `avg_price` | ct/kWh | average price of the planned grid charge | Grid charging started / adjusted / ended |
| `basis` | – | basis of the approval: live (live check), backtest (on the learned days) or none | Price forecast: quality changed |
| `below` | % | next lower step tried (5 % grid) | Automatic target state of charge changed |
| `bt_days` | days | days in the backtest | Price forecast: quality changed |
| `by_user` | – | true = changed by a person (confirmed), false = by an automation or the integration | Grid operator setting changed |
| `capacity_kwh` | kWh | usable battery capacity used in the calculation | Automatic target state of charge changed |
| `case` | – | case of the reason: soc = state of charge (or discharge floor + 5 %) already at the maximum, covered = need covered, partial = only partly covered, max = only the maximum covers, cost = cost criterion | Automatic target state of charge changed |
| `caution` | 0.4–1.0 | learned caution (1.0 = as set) | Automatic target state of charge changed |
| `cost_below_eur` | € | cost of the next lower step (cost criterion) | Automatic target state of charge changed |
| `cost_eur` | € | cost at the chosen target: grid charging + later grid energy at dear times − feed-in of spilled PV | Automatic target state of charge changed |
| `cost_max_eur` | € | cost at the maximum | Automatic target state of charge changed |
| `day` | date | day judged | Grid charging caution adjusted; Solar shift planned / none today; Solar shift learned |
| `day_type` | – | day type: surplus, tight, deficit, dark (dark doldrums), learning = still learning (< 3 days) | Solar shift planned / none today |
| `days` | days | days with at least 8 learned quarter hours | Solar forecast correction active / off; Price forecast: quality changed; Price forecast / grid charging: setting changed; Price forecast: backtest |
| `empty_kwh` | kWh | grid draw while the battery was at its discharge limit | Grid charging caution adjusted |
| `end` | time | end of the written charge window | Grid charging started / adjusted / ended; Price forecast trained; Spot prices from SMARD |
| `error` | – | fetch error: step and error type (e.g. TimeoutError) | Price forecast: internet data missing / available; Spot prices from SMARD |
| `feedin_ct` | ct/kWh | feed-in tariff set | Automatic target state of charge changed |
| `frm` | % · 0.4–1.0 | value before: target state of charge (automatic target) or caution (caution adjusted) | Automatic target state of charge changed; Grid charging caution adjusted; Price forecast: other source |
| `full_time` | time | time the battery became full (empty = did not get full) | Solar shift learned |
| `grid_kwh` | kWh | planned grid energy (grid charging, automatic target); for the caution: charged from the grid into the battery overnight | Grid charging started / adjusted / ended; Automatic target state of charge changed; Grid charging caution adjusted; Charging power planned |
| `hours` | – | hours learned in this portion | Price forecast trained |
| `how` | – | trigger: manual = button, auto = by itself (stored daily balance unusable, re-learned) | Learning reset / daily balance re-learned |
| `key` | – | changed setting (switch) | Price forecast / grid charging: setting changed |
| `keys` | – | registers another system changed | Another system took over |
| `kw` | kW | charge power set (grid charging; not the power written in a hold window) or brake power set (solar shift) | Grid charging started / adjusted / ended; Charging slowed / brake adjusted |
| `kw_max` | kW | upper limit of the charging power (*Charging power, maximum*) | Grid charging started / adjusted / ended; Price forecast / grid charging: setting changed; Charging power planned |
| `kw_min` | kW | lower limit when adapting the power (20 % of the rated power) | Grid charging started / adjusted / ended; Price forecast / grid charging: setting changed; Charging power planned |
| `level_hours` | h | known hours behind the level correction (effective from 12) | Price forecast: level adjusted |
| `level_offset_ct` | ct/kWh | level correction of the weather model: median of real price minus estimate of the known hours (at most ±15 ct) | Price forecast: level adjusted |
| `mae_base_ct` | ct/kWh | mean error of “like today” (baseline) | Price forecast: quality changed; Price forecast: backtest |
| `mae_ct` | ct/kWh | mean error of the estimate | Price forecast: quality changed; Price forecast: backtest |
| `mae_nn_pct` | % | mean absolute error of the forecast with the correction, in % of clear-sky energy (weighted, last 60 days) | Solar forecast correction active / off |
| `mae_raw_pct` | % | the same without the correction | Solar forecast correction active / off |
| `margin_pct` | % | effective consumption margin = margin set × caution | Automatic target state of charge changed |
| `max` | % | maximum (target state of charge slider) | Automatic target state of charge changed |
| `minutes` | min | duration of off-grid operation | Power cut – off-grid / grid back |
| `mis_kwh` | kWh | mis-charge of the day = smaller of grid_kwh and spill_kwh | Grid charging caution adjusted |
| `mode` | – | grid charging: off / limit (price limit) / auto; backup mode: app mode 0x3647 (on: 2 = backup; off: previous mode 0/1/3) | Grid charging started / adjusted / ended; Backup mode on / off |
| `need_kwh` | kWh | energy missing up to the target state of charge | Grid charging started / adjusted / ended |
| `next_kw` | kW | planned power of the next charging block | Grid charging started / adjusted / ended |
| `offset_min` | min | learned offset of the release time | Solar shift planned / none today; Solar shift learned |
| `ok` | yes/no | quality proven (≥ 14 days and closer than “like today”) | Price forecast: quality changed; Price forecast / grid charging: setting changed; Price forecast: backtest |
| `pct` | % | grid charging: charge window power in % of rated power (hold: 1 %); solar shift: charge power limit 0x364D in % of rated power | Grid charging started / adjusted / ended; Charging slowed / brake adjusted; Full charge power released; Charge power limit changed elsewhere |
| `power_plan` | Liste | planned charging blocks with power: start–end · kW · kWh from the grid · average price in ct/kWh | Grid charging started / adjusted / ended; Charging power planned |
| `price` | ct/kWh | electricity price now | Grid charging started / adjusted / ended |
| `pv_kwh` | kWh | solar forecast of the next 24 h (else the PV sensor from the options), for information; the search itself uses the PV series per quarter hour | Automatic target state of charge changed |
| `reason` | – | grid charging ended: plan, error, override, off, stop, unload, other; release: time, export, behind, grid, end, stop, unload, mode_off, control_off | Grid charging started / adjusted / ended; Full charge power released; Price forecast learns again |
| `register` | – | address of the changed register (hexadecimal) | Grid operator setting changed |
| `release_at` | date and time | planned release of full charge power | Solar shift planned / none today; Charging slowed / brake adjusted |
| `removed_checks` | Zahl | dropped comparisons of the old model in the live quality check | Price forecast quality check starts again |
| `result` | – | result of unlocking: ok, wrong = wrong password, blocked = too many failed attempts, no_password = no password set | Expert mode unlocked / unlock failed / locked |
| `retry_at` | time | time of the next try | Price forecast: internet data missing / available |
| `rule` | – | grid operator rule: 14a = § 14a EnWG (dimming the grid draw), eeg9 = § 9 EEG or grid connection agreement (feed-in limit) | Grid operator setting changed |
| `run_ms` | ms | computing time of the search for the target | Automatic target state of charge changed |
| `saved_pct` | % | original charge power limit 0x364D, restored after the brake | Charging slowed / brake adjusted |
| `shaped` | yes/no | power adapted: the window charges below the upper limit | Grid charging started / adjusted / ended; Charging power planned |
| `shift` | yes/no | shift today (true) or not (false) | Solar shift planned / none today |
| `short` | kWh | grid energy forecast at the chosen target: at dear times plus house consumption from the grid during charge or hold windows | Automatic target state of charge changed |
| `short_below` | kWh | the same at the next lower step | Automatic target state of charge changed |
| `short_max` | kWh | the same at the maximum | Automatic target state of charge changed |
| `soc` | % | state of charge of the battery; for backup mode: reserve in backup mode 0x3651 | Grid charging started / adjusted / ended; Automatic target state of charge changed; Power cut – off-grid / grid back; Backup mode on / off |
| `source` | – | estimate level: model, profile, yesterday, none | Price forecast: internet data missing / available |
| `spill_kwh` | kWh | PV fed in because the battery is full (automatic target: forecast; caution: measured at state of charge ≥ 98 %) | Automatic target state of charge changed; Grid charging caution adjusted |
| `spill_max_kwh` | kWh | the same at the maximum | Automatic target state of charge changed |
| `spot_source` | – | source of the spot prices: energy-charts or smard | Price forecast trained; Spot prices from SMARD |
| `start` | time | start of the written charge window | Grid charging started / adjusted / ended; Price forecast trained; Spot prices from SMARD |
| `surplus_kwh` | kWh | average solar surplus of the last 7 days at home (without days of higher demand) | Solar shift planned / none today |
| `target` | % | target on-grid discharge limit 0x3644 (manual reserve) | Backup reserve written / differs |
| `target_soc` | % | target state of charge in use (automatic or set) | Grid charging started / adjusted / ended |
| `tariff_a` | ct/kWh | learned fixed part of the conversion tariff = a + b × spot | Price forecast: level adjusted |
| `tariff_b` | – | learned factor of the conversion (e.g. 1.19 with VAT) | Price forecast: level adjusted |
| `tariff_pairs` | – | hours with spot and own tariff price (spot → tariff conversion) | Price forecast: internet data missing / available; Price forecast trained; Price forecast: level adjusted |
| `threshold` | ct/kWh | price threshold “worthwhile up to” or price limit | Grid charging started / adjusted / ended |
| `to` | % · 0.4–1.0 | value after (as frm) | Automatic target state of charge changed; Grid charging caution adjusted; Price forecast: other source |
| `trained_days` | days | days in the weather model (usable from 14) | Price forecast: internet data missing / available; Price forecast trained; Price forecast: other source |
| `use_in_plan` | yes/no | switch *Use price forecast in the plan* | Price forecast: quality changed |
| `value` | – | value written, in the unit of the entity | Grid operator setting changed; Price forecast / grid charging: setting changed |
| `veto` | yes/no | the live check (from 3 days) contradicts the backtest | Price forecast: quality changed |
| `why` | – | reason of the change: mis = mis-charge, short = battery empty | Grid charging caution adjusted |
| `window` | – | kind of window: price, reserve (fill the reserve), hold | Grid charging started / adjusted / ended |
<!-- log-variables:end -->

---

## 14. Appendix C – Artificial intelligence and the EU AI Act

As of 2 January 2027. This chapter is the developer's own assessment, not legal advice. What counts is the Regulation itself and, in the end, the case law of the Court of Justice of the EU; the Commission's guidelines help with interpretation.

### 14.1 Result

- **Two components are AI in the sense of the AI Act, Regulation (EU) 2024/1689:**
  - the **learned correction of the solar forecast**, a small neural network,
  - the **weather model of the price forecast**, a nearest-neighbour method that learns from 90 days of weather and spot prices.
- **Everything else is rule-based automation or simple statistics**, and so not AI in the sense of the Regulation. This covers the grid-charging plan, the automatic target state of charge, the learned caution, the consumption and PV profiles, the weighting of the solar sources and the residual analysis.
- **In practice the AI Act creates no obligations for this project:**
  - The integration is released under a free open-source licence (MIT). It is neither a prohibited practice nor a high-risk system, and it does not fall under Article 50. For such systems the Regulation does not apply (Article 2(12)).
  - Anyone using it privately at home is, as a natural person in a purely personal, non-professional activity, exempt from the deployer obligations (Article 2(10)).
  - It is not high-risk. Annex III point 2 covers AI systems intended to be used as **safety components** in the management and operation of critical digital infrastructure, road traffic, or in the supply of water, gas, heating or **electricity**. The integration only controls a private home battery behind the grid connection and takes no part in operating the electricity supply. Above all, the AI components are not safety components within the meaning of Article 3(14) (recital 55): they only change forecasts, and the protection limits are fixed rules.
- **Voluntary safeguards still apply:** both AI components can be switched off, show their learning state and act only when they are demonstrably better than a simple reference rule. Every decision is logged with its reason.

### 14.2 Principle and rules

**What is an AI system?** Article 3(1) defines the term; the Commission's guidelines break the definition down into seven elements. An AI system is
1. machine-based,
2. designed to operate with varying levels of autonomy,
3. may exhibit adaptiveness after deployment,
4. works towards explicit or implicit objectives;
5. it infers from the input it receives how to generate outputs,
6. such as predictions, content, recommendations or decisions,
7. that can influence physical or virtual environments.

Element 5, **inference**, is the decisive one. It separates AI from conventional software that follows given rules. According to recital 12 and the Commission's guidelines, techniques that infer are above all **machine learning** (learning from data, for example supervised learning and neural networks) and logic- and knowledge-based approaches.

**What is explicitly outside** (Commission guidelines C(2025) 5053, paragraphs 41–51):
- **systems for improving mathematical optimisation** or for accelerating long-established methods such as linear or logistic regression (paras 42–45);
- **basic data processing** following fixed instructions, including sorting, filtering, averages, and descriptive analysis and visualisation (paras 46–47);
- **classical heuristics**, i.e. rules, experience-based values or search methods without learning from data (para 48);
- **simple prediction systems** whose performance can be achieved with a basic statistical learning rule – even if machine learning is technically used – such as "historical mean" or "like last week" (paras 49–51).

**When does the Regulation not apply even though AI is inside?**
- **Article 2(12):** not to AI systems released under free and open-source licences, unless they are placed on the market or put into service as high-risk AI systems, as a prohibited practice (Article 5) or as an AI system that falls under Article 50. The exemption does not apply if the software is provided against a price or otherwise monetised, for example through paid support; publishing it on GitHub alone is not monetisation (recital 103).
- **Article 2(10):** not to the obligations of deployers who are natural persons using AI in the course of a purely personal, non-professional activity.

**Timeline** (with the changes made by Regulation (EU) 2026/1744, the "Digital Omnibus on AI", in force since 27 July 2026):
- since 2 February 2025: definitions, prohibitions (Article 5) and AI literacy (Article 4). Since 27 July 2026, Article 4 requires providers and deployers to take measures to support the AI literacy of their staff, but no specific level of knowledge of any individual.
- since 2 August 2026: transparency obligations (Article 50); for machine-readable marking (Article 50(2)) of generative systems placed on the market before 2 August 2026, a transition period until 2 December 2026;
- from 2 December 2027: obligations for high-risk systems under Annex III;
- from 2 August 2028: obligations for high-risk AI in products under Annex I.

**Rules the project sets itself** (for both AI components):
1. The AI only changes **forecasts**, never a write to the inverter directly. Between forecast and register there are always the fixed protection rules: no discharge into the grid, minimum state of charge, § 14a EnWG and § 9 EEG, the manufacturer's limits.
2. **Only with evidence:** an AI component takes effect only once it is better than a simple reference rule on the plant's own data. If it falls behind, it stops taking effect.
3. **Can be switched off** with its own switch, without harming the other functions.
4. **Traceable:** learning state in the card; switching on, switching off and quality are logged with their reasons.
5. **Bounded:** corrections have fixed limits.
6. **Own implementation** without third-party libraries and without cloud AI. It learns only from the plant's own measurements and from freely available weather and spot-price data, without personal data of third parties.

### 14.3 Details per component

| Component | Method | AI in the sense of the Regulation? | Reason | Effect and safeguards |
|---|---|---|---|---|
| Learned correction of the solar forecast (4.5) | neural network 8-8-1, supervised learning from quarter hours | **yes** | machine learning from data; infers the correction itself (element 5) | forecast only; from 60 days and only with ≥ 3 % less error; limited to ±30 % of the clear-sky energy; switch *Learned correction of the forecast* |
| Weather model of the price forecast (4.1) | k-nearest neighbours (K = 25) over wind, sun, temperature, day type, hour, bridge day; 90 days | **yes** (cautious classification) | supervised, instance-based learning from data without a fixed formula; the guidelines do not name the method. It stays outside the simple prediction systems (paras 49–51) only as long as it is better than "tomorrow like today" – which is exactly the condition for using it | forecast only; in the plan only with the switch *Use price forecast in the plan* and proven quality; cautious value P10; charging only at known prices |
| Level correction and tariff conversion (part of the price forecast) | median of the deviations; linear relation tariff = a + b · spot | no (on their own) | simple statistics and linear regression (paras 42, 46) | limited to ±15 ct; acts only on the weather model |
| Fallback levels of the price forecast | own prices of the last 28 days; "tomorrow like today" | no | simple prediction (paras 49–51) | band at least ±8 % |
| Weighting of the solar sources, effective power, shading map, drift | running errors, factors, averages | no | simple statistics (paras 46, 49–51) | forecast only |
| Residual analysis | group means with standard error | no | descriptive analysis (para 47) | only hints in the card |
| Day type, consumption and PV profile, daily consumption, extra demand, release time | averages and ratios per hour or day | no | simple prediction (paras 49–51) | start values, learning state in the card |
| Learned caution for grid charging | fixed step rule: one step down after a mis-charge, one step up after a shortfall (0.4–1.0) | no | rule without learning a model (para 48) | switch *Grid charging learn caution*; log |
| Automatic target state of charge | search over plan runs: simulate every level, take the cheapest | no | classical search over a few fixed levels using a cost rule set by humans; no learning, no reasoning from encoded knowledge (recital 12; paras 46, 48) | the maximum stays the limit; switch |
| Grid-charging plan, adapt power, hold, reserve, solar shift | fixed rules and simulation | no | predefined instructions (paras 46, 48) | protection rules, switches, log |

**If someone uses the integration professionally** (for example an installer for customer plants), the exemption for private use does not apply. The classification as not high-risk remains; as a fallback, Article 6(3) sets out when a system listed in Annex III is nevertheless not high-risk. The open-source exemption also covers modified versions as long as they are freely licensed, not monetised and not high-risk. Anyone distributing a modified version under their own name must check the classification themselves (for the change of role with high-risk systems: Article 25).

**Sources:**
- Regulation (EU) 2024/1689 (AI Act), Articles 2, 3 (points 1, 14, 62), 4, 5, 6, 25, 50, 113, Annex III, recitals 12, 55, 103: https://eur-lex.europa.eu/eli/reg/2024/1689/oj
- Regulation (EU) 2026/1744 (Digital Omnibus on AI), OJ of 24 July 2026, in force since 27 July 2026: https://eur-lex.europa.eu/eli/reg/2026/1744/oj
- Commission guidelines on the definition of an AI system, C(2025) 5053 of 29 July 2025: https://ai-act-service-desk.ec.europa.eu/
- Directive (EU) 2022/2557 (resilience of critical entities), Article 2 point 4 – Article 3(62) of the AI Act refers to it for the term "critical infrastructure"
