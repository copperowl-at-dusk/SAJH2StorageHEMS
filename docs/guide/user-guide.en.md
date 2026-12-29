**English** · [Deutsch](user-guide.de.md) · [简体中文](user-guide.zh-Hans.md)

# User guide MAG-Ampere-Storage-Pro-Connect

Version 2.4.0b1. This guide describes the whole system: what it does, how it decides, what every setting does and which behaviour to expect. In Home Assistant it opens from the **?** button in every card.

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

---

## 1. At a glance

| Question | Answer |
|---|---|
| What is it? | A local Home Assistant integration for Ampere Storage Pro / SAJ H2 / SAJ HS2 hybrid inverters with a battery. It talks to the inverter directly over Modbus TCP – no cloud, no third-party libraries. |
| What does it read? | All registers of the SAJ H2 protocol: PV, battery, grid, meters, settings (about 450 entities, most of them disabled by default). |
| What does it decide? | **Grid charging** at cheap prices, **solar shift** into the midday peak, **backup reserve** for power cuts. |
| What does it learn? | Daily balance and consumption profile from the long-term statistics, the quality of each solar forecast source, the effective peak power of your PV plant, the best moment for the solar shift. |
| What does it write? | Only five things, and only if you allow it: charge window 7 (grid charging), charge power limit 0x364D (solar shift), on-grid discharge limit 0x3644 (manual reserve), the clock, and registers you change yourself. |
| Default? | **Writing is off.** Every control plans first and shows what it would do. |

**The essentials in three sentences:** The integration collects prices, weather forecasts and the measured behaviour of your house, learns from them and decides when the battery is charged, slowed down or saved. Every decision is listed with its reason in the activity log and in the cards. Writing must be allowed explicitly; without it you only see the plan.

---

## 2. The whole system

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

| Quantity | Meaning | Made by | used by |
|---|---|---|---|
| Meta forecast P10 … P90 | PV power per 15 min with band | solar forecast | forecast interface, card |
| `pv_kw` (P50) | expected PV power | forecast interface | grid charging (24 h sum) |
| P25 | cautious PV power | solar forecast | predictive charging |
| Hourly consumption profile | mean house load and PV per hour of day | daily balance | predictive charging |
| Day type | surplus · tight · deficit · dark doldrums | daily balance | solar shift |
| Night need | load from PV end to the next PV start | daily balance | backup reserve |

**Outputs**

| Output | Register | Written by | Condition |
|---|---|---|---|
| Charge window 7 (start, end, weekday, power), mask, app mode, operation outside the windows | 0x3604, 0x3647, 0x365F and window 7 | grid charging | *Allow writing* + switch *Grid charging control* |
| Battery charge power limit | 0x364D | solar shift | *Allow writing* + switch *Solar shift control* |
| On-grid discharge limit | 0x3644 | backup reserve (manual) | *Allow writing* + *Backup reserve automatic* off |
| Clock | time registers | button *Sync inverter time* | *Allow writing* |
| Sensors, cards, activity log | – | all | always |

---

## 3. Getting started

1. **Install** through the Marketplace (formerly HACS): custom repository `https://github.com/copperowl-at-dusk/MAG-Ampere-Storage-Pro-Connect` as *Integration*, install, restart Home Assistant.
2. **Set up**: Settings → Devices & services → *Add integration* → MAG-Ampere-Storage-Pro-Connect. Enter the IP address; port 502 and unit ID 2 usually fit.
3. **Dashboard**: paste [`dashboards/pv-anlage.yaml`](../../dashboards/pv-anlage.yaml) into the raw configuration editor of an empty dashboard. Tabs: Übersicht (overview) · Parametrierung (settings) · Solarverschiebung (solar shift) · Solarprognose (solar forecast) · Wartung (maintenance).
4. **Watch**: let it only plan for a few days. The cards show what would happen and why.
5. **Switch on**: first switch off the KiwiGrid/EKD HEMS, then set **Allow writing** under *Configure* → *Connection, plant and grid charging* and switch on the control you want.
6. **Solar forecast** (optional): *Configure* → *Solar forecast* → switch on, enter tilt and azimuth, choose a source. Add Solcast later in its own step.

---

## 4. Concept and rules per function

### 4.1 Grid charging by price

**Goal:** buy and store electricity when it is clearly cheaper than later.

**Principle:**
1. Prices come from the Tibber action `tibber.get_prices` (refreshed every 15 min, plan every minute).
2. Each interval gets its own threshold "pays off up to": **75 % quantile of the later prices × efficiency − minimum spread**. In mode *Price limit* the threshold is your fixed limit (no minimum spread).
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
- How: charge window 7 at 1 % power. The window ends in the inverter by itself, even if Home Assistant fails.
- PV surplus during a hold interval is counted as not stored, to stay on the safe side.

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

**Goal:** keep enough energy for a power cut.

**Principle:** reserve (kWh) = (on-grid discharge limit 0x3644 − off-grid limit 0x3645) × capacity. Below the on-grid discharge limit the battery stops discharging while the grid is there; the rest is ready for a power cut.

**Automatic (preview):** when the dark-doldrums probability reaches the *dark-doldrums threshold*, the card shows the reserve for 12 h of the learned night load × 1.2. Nothing is written yet.

**By hand:** switch *Backup reserve automatic* off, set *Backup reserve manual* (5–95 %, the card shows the kWh). The integration writes 0x3644 and checks the protective rules (value > off-grid limit + 5 and < charge limit − 5). If another system changes the value, it writes again after 10 min, with doubling intervals up to 6 h if it keeps changing.

**Expected behaviour:** back on *automatic*, the last written value stays in the inverter. Without *Allow writing* the card says "Writing is off".

**Inverter feedback** (grid charging card, below the reserve): on grid or off grid (power cut, from the inverter state 0x4004, every 15 s), the active app mode (0x4022, with a hint when it differs from the set 0x3647), a bar with state of charge, off-grid limit and reserve, and the energy available in a power cut ((state of charge − off-grid limit) × capacity). Below it target and actual of 0x3644, 0x3645, 0x3646 and 0x3651 (read every 5 min, read back right after each write): ✓ with time = written and confirmed, ✗ = the inverter reports another value (with reason), "read" = no target. Plus the binary sensor *Backup reserve not confirmed* (problem while target ≠ actual), the sensor *Backup energy available* and activity-log events (off-grid started and ended with duration, reserve written, reserve differs); the overview card shades off-grid operation in its chart.

### 4.5 Solar forecast

**Goal:** the best possible PV forecast for 48 h in 15-minute steps, adapting itself to winter, summer and your plant.

**Principle:**
1. **Sources** (own requests): Open-Meteo DWD ICON (irradiance on the module plane), Forecast.Solar public (today and tomorrow), Solcast hobbyist (optional, at most 8 requests per day). Satellite irradiance serves as measured reference.
2. **Error per source:** every forecast is archived with its lead time (0–6 h, 6–24 h, 24–48 h) and compared with the measured PV. Errors count relative to the clear-sky energy so winter and summer weigh alike. Memory: half-life 21 days.
3. **Meta forecast:** each source is corrected by its learned factor and weighted with 1 / error variance. The most accurate source gets the largest weight. Result: P10 … P90.
4. **Plant model:** a Kalman filter compares measured PV with the satellite irradiance and estimates the **effective peak power** (module power × system losses). After one year its trend (ageing) follows. A shading map by sun position collects the rest. Snow or outages are rejected.
5. **Hand-over:** P50 to the forecast interface, P25 to predictive charging. An external `set_forecast` from the last 6 h is not overwritten at the forecast interface; predictive charging still uses the own P25.

**Status light per source:** green = up to date · yellow = not up to date, still used · red = not reachable, not used · grey = off. Only green and yellow sources are used.

**Expected behaviour:** the forecast works after the first source is set up. In the first days all weights are similar; over time the most accurate source dominates. The card shows the day-ahead forecast (6–24 h lead) as a dashed line over the measured PV, with the deviation.

### 4.6 Activity log and overview

Every decision is logged with its reason (7 days, survives restarts): grid charging started, changed, ended; daily decision, brake and release of the solar shift; learning steps; take-over by another system; problems. The overview card shows PV, house, battery and grid over 12/24/48 h with charge and brake phases shaded.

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

---

## 5. All settings and their effect

### 5.1 Integration options (Configure)

The options open as a menu with three parts; each is saved on its own.

**Connection, plant and grid charging**

| Setting | Effect | Default |
|---|---|---|
| Name | device name and prefix of the entity names | Ampere.StoragePro |
| IP address, Modbus TCP port, unit ID | connection to the inverter | –, 502, 2 |
| Polling interval | seconds between two polls; shorter = faster but more load | 15 s |
| Battery nominal capacity | used when the inverter reports no capacity | 16 kWh |
| Inverter nominal power | converts the percent power limits to kW | 6 kW |
| PV nominal power | basis of the solar shift feed-in limit and start value of the solar forecast | 8 kW |
| Read all registers | extended register table, staggered and KiwiGrid-safe | on |
| **Allow writing** | operation registers may be written; without it everything only plans | **off** |
| Expert mode | expert registers writable as well | off |
| **Writes only by administrators** | users without admin rights can see everything but cannot change anything that writes to the inverter; automations are not affected | **on** |
| Tibber home | nickname of the home (empty = first) | – |
| PV forecast sensor | fallback for the 24 h PV sum when no series is there | – |
| Absence calendar | events mark absence | – |
| Higher-demand calendar | events mark times with more consumption (parties, preparation) | – |
| PV feed-in limit, base load, flexible load, max storage charge power, clipping safety reserve | stored, no effect yet (for later control features) | – |

**Solar forecast**

| Setting | Effect | Default |
|---|---|---|
| Own solar forecast on | starts requests, learning and hand-over | on (suggested in the step) |
| Module tilt | 0 = flat, 90 = vertical | 35° |
| Module azimuth | 0 = south, −90 = east, 90 = west | 0° |
| Open-Meteo, Forecast.Solar | sources without account | both on |
| Enter the forecast in the field *PV forecast sensor* | enters the own sensor as fallback | on if the field is empty |

Changing tilt, azimuth or PV nominal power resets what the solar forecast has learned; Solcast is kept.

**Add Solcast:** create a free hobbyist account, enter the rooftop in the Solcast toolkit, paste the API key. The key is checked at once; then you choose the rooftop. An empty key removes Solcast.

### 5.2 Entities you operate

**Grid charging**

| Entity | Effect | Range, default |
|---|---|---|
| Grid charging mode | off · price limit · automatic | off |
| Grid charging control | writes the plan to charge window 7 | off |
| Grid charging predictive | forecast the state of charge instead of filling the gap to the target | off |
| Grid charging price limit | threshold in mode *Price limit* | −20 … 100 ct/kWh, 22 |
| Grid charging target state of charge | upper limit of grid charging | 10 … 100 %, 80 |
| Grid charging power | power in the charge window | 0.5 … 20 kW, 3 |
| Grid charging minimum spread | advantage an interval must bring at least | 0 … 30 ct/kWh, 5 |
| Grid charging efficiency | losses when charging and discharging | 60 … 100 %, 90 |
| Grid charging PV credit | share of the PV forecast that lowers the target | 0 … 100 %, 50 |
| Grid charging price surcharge | fixed surcharge on every Tibber price | −20 … 40 ct/kWh, 0 |
| Grid charging consumption margin | safety margin on the learned load | 0 … 50 %, 10 |
| Grid charging fill reserve | charges a raised reserve from the grid, whatever the price | on |
| Grid charging reserve reached within | time from raising the reserve | 1 … 48 h, 12 |
| Grid charging reserve price cap | no reserve charging above this price (0 = no cap) | 0 … 100 ct/kWh, 0 |
| Grid charging hold in cheap hours | keeps the charge in cheap intervals if it pays off (predictive only) | on |

**Solar shift**

| Entity | Effect | Range, default |
|---|---|---|
| Solar shift mode | off · automatic | off |
| Solar shift control | writes the brake to 0x364D | off |
| Solar shift brake power | charge power during the brake | 0.2 … 6 kW, 1 |
| Solar shift latest release | time after which it never brakes | 11 … 16 h, 14 |
| Solar shift feed-in limit | release when export reaches this share of the PV nominal power | 30 … 100 %, 60 |
| Reset solar shift learning | clears offset and history | button |

**Backup reserve and daily balance**

| Entity | Effect | Range, default |
|---|---|---|
| Backup reserve automatic | on = calculated preview, off = the value by hand is written | on |
| Backup reserve manual | on-grid discharge limit in % | 5 … 95 % |
| Dark-doldrums threshold | from this probability the preview raises the reserve | 0 … 100 %, 50 |
| Re-learn daily balance | discard all learned days and evaluate again | button |
| Sync inverter time · Read inverter time | set or read the inverter clock | buttons |

**Main sensors:** grid charging plan · solar charge shifting · daily balance · night need · backup reserve · backup energy available · backup reserve not confirmed · PV forecast 24 h · dark-doldrums probability · solar forecast 24 h · effective peak power · activity log · battery health · inverter clock offset · four flow sensors (PV, battery, grid, house).

### 5.3 Registers and protective rules

- **op** – operation registers (windows, limits, app mode): writable with *Allow writing*.
- **expert** – only in expert mode.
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
| Shading map | solar forecast | all sun positions of the year (about 160 at 51° N) | per position from 5 values |
| Ageing (drift) | solar forecast | 365 days | after one year |
| Higher demand (calendar) | daily balance, grid charging | 24 hours in higher-demand events | at once (start value 1.3) |

One value is one quarter hour with daylight; in winter about 25–35 come together per day, in summer more. The peak power only counts quarters with ≥ 150 W/m² irradiance, far fewer in winter.

---

## 7. Cards and dashboard

| Card | Content |
|---|---|
| `ampere-overview-card` | what the battery does now and why, power over time, totals, events |
| `ampere-grid-charge-card` | prices, thresholds, plan, state-of-charge forecast, backup reserve with switch, learning progress |
| `ampere-shift-card` | daily decision, brake, release, history, learning progress |
| `ampere-solar-card` | meta forecast, sources with status light, forecast against measurement, accuracy, plant, learning progress |
| `ampere-balance-card` | daily balances, night need, surplus, day type, learning progress |
| `ampere-battery-card` | battery health, SOH, temperature, cycles |
| `ampere-clock-card` | inverter clock and offset |

Every card finds its sensor itself and follows the language of your profile. The **?** button at the top right opens this guide at the matching section.

---

## 8. Safety and running alongside other systems

- **Writing is off by default.** Switch off the KiwiGrid/EKD HEMS before switching on a control, otherwise both systems overwrite each other.
- **Only administrators write** (option, default on): registers, grid charging, solar shift, reserve and `set_forecast` refuse changes by users without admin rights; automations and scripts without a user stay allowed. Every write names the user in the log.
- **No write storms**: after an error grid charging, solar shift and reserve wait 5 min, then twice as long up to 2 h; a broken SOC rule is only retried after a change. A write budget of at most 20 writes per register per hour and 150 per day applies on top. Restoring (charge window off, original mode and charge power) is never blocked by the budget.
- **Restart and reload**: stop, unload and reload wait for a running step and then restore (brake, charge window).
- **Answers of the forecast providers** are checked for size and plausibility; a late Modbus answer is never taken as the answer to the next request.
- The integration detects changes by others for grid charging and switches that control off; the manual reserve writes again at most every 10 min. The solar shift only checks 0x364D before braking (if it is already lower, it does not brake that day).
- When Home Assistant stops, grid charging and the solar shift restore what they changed; the manual reserve keeps its value on purpose.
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

Detailed logs: in `configuration.yaml` under `logger:` add `custom_components.ampere_modbus: debug`.

---

## 10. Outlook

Planned (see [dev_strategy.md](../../dev_strategy.md)):
- Automatic backup reserve that sets 0x3644 itself from dark doldrums and night need.
- Residual-error analysis of the solar forecast with hints on systematic errors; a neural network after about 60 days of data (with its own learning progress).
- Own day-ahead price forecast beyond the known Tibber prices (up to about +48 h), based on wind, solar and load forecasts. This lets the plan see expensive hours earlier.
- Controllable consumers under § 14a EnWG and mixed-storage billing (MiSpeL) to replace the EKD HEMS.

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
