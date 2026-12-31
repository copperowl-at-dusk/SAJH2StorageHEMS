**English** · [Deutsch](README.de.md) · [简体中文](README.zh-Hans.md) · [Handleiding (NL)](docs/guide/user-guide.nl.md)

# SAJ H2 Storage HEMS

Local Home Assistant integration for **SAJ hybrid inverters of the H2 series** with the SAJ high-voltage battery **B2** and the SAJ all-in-one system **HS2** (same battery modules), via Modbus TCP – no cloud, no third-party libraries. It also works with the **Ampere.StoragePro (Ampere Storage Pro)** storage system in the version with an SAJ inverter. It was sold by Energiekonzepte Deutschland (EKD, Leipzig); EKD ceased business after insolvency proceedings were opened on 1 December 2026. The integration runs locally and needs no service of the vendor.

![System picture](docs/images/system-house.en.svg)

**What it does at a glance**

| | |
|---|---|
| Reads | all registers of the SAJ H2 protocol: PV, battery/BMS, grid, energy counters, meters, settings (≈ 450 entities, most disabled by default) |
| Controls (optional) | charge/discharge slots, limits, app mode – writing is **off** until you enable it |
| Plans | grid charging at cheap Tibber prices, filling a raised reserve, holding the charge in cheap hours, solar charge shifting into the midday peak, backup reserve for dark doldrums |
| Learns | daily balance from Home Assistant's long-term statistics (night need, solar surplus, day type), with absence and higher-demand calendars; an own solar forecast that weights its sources by accuracy |
| Shows | eight dashboard cards for PC and phone, in five languages, accessible (Apple HIG / WCAG AA) |
| Languages | German, English, Dutch, Simplified Chinese, Japanese; others fall back to English |

**User guide** (system, settings, expected behaviour, concept): [docs/guide/user-guide.en.md](docs/guide/user-guide.en.md) – in Home Assistant through the **?** button of every card. Open field tests: [Appendix A](docs/guide/user-guide.en.md#12-appendix-a--field-tests-open-tests).

Everything that changes the inverter is **planning-only by default**: you see what would happen first and switch control on when you trust it.

---

## Contents
1. [Cards](#cards)
2. [Requirements](#requirements)
3. [Installation](#installation)
4. [Setup](#setup)
5. [Features](#features) – overview · grid charging · solar charge shifting · daily balance · re-learn and self-repair · backup reserve and forecast input · own solar forecast · inverter clock · battery health · register access
6. [Safety and KiwiGrid/EKD coexistence](#safety-and-kiwigridekd-coexistence)
7. [Languages and accessibility](#languages-and-accessibility)
8. [Upgrading](#upgrading)
9. [Troubleshooting](#troubleshooting)
10. [Development](#development)
11. [License and credits](#license-and-credits)

---

## Cards

The integration creates its own dashboard **PV system** in the sidebar (five tabs: overview, settings, solar shift, solar forecast, maintenance; the whole-system card first). Changes you make stay; the action `ampere_modbus.rebuild_dashboard` sets it back. The same layout is in [`dashboards/pv-anlage.yaml`](dashboards/pv-anlage.yaml) for pasting by hand (⋮ → *Edit* → ⋮ → *Raw configuration editor*). Screenshots use demo data.

| Card | Desktop | Phone |
|---|---|---|
| Solar forecast `ampere-solar-card` | ![](docs/images/solar-card-desktop.png) | ![](docs/images/solar-card-phone.png) |
| Overview `ampere-overview-card` | ![](docs/images/overview-card-desktop.png) | ![](docs/images/overview-card-phone.png) |
| Grid charging `ampere-grid-charge-card` | ![](docs/images/grid-charge-card-desktop.png) | ![](docs/images/grid-charge-card-phone.png) |
| Solar charge shifting `ampere-shift-card` | ![](docs/images/shift-card-desktop.png) | ![](docs/images/shift-card-phone.png) |
| Daily balance `ampere-balance-card` | ![](docs/images/balance-card-desktop.png) | ![](docs/images/balance-card-phone.png) |
| Battery health `ampere-battery-card` | ![](docs/images/battery-card-desktop.png) | ![](docs/images/battery-card-phone.png) |
| Inverter clock `ampere-clock-card` | ![](docs/images/clock-card-desktop.png) | ![](docs/images/clock-card-phone.png) |

The cards are shipped with the integration and added as dashboard resources automatically on start (Settings → Dashboards → Resources). Every card finds its sensor by itself; all options are optional:

```yaml
type: custom:ampere-grid-charge-card   # also: ampere-overview-card, ampere-shift-card,
title: Grid charging                   #       ampere-balance-card, ampere-battery-card, ampere-clock-card
# entity: sensor.<device>_grid_charging_plan
# hours: 36            (grid charge card: visible price period)
# history_hours: 48    (grid charge card: reserve / dark-doldrums history)
# days: 21             (balance card: days shown, max. 28)
# history_days: 30     (battery card: SOH/temperature trend)
# events: 8            (overview card: events before "Show all"; hours: 12/24/48 = initial period, default 24)
```

## Requirements

- Home Assistant 2025.1 or newer (test environment 2026.2; in daily use on the current release).
- SAJ H2 or HS2 inverter (also inside the Ampere.StoragePro), reachable by Modbus TCP (port 502, unit id usually 2) – directly or via the SAJ communication module.
- Not every Ampere storage system is SAJ hardware: the older **Ampere.Storage** (made by SolarMax) is not supported. The datasheet values of the newer Ampere.StoragePro E3 do not match H2 and B2; check its type plate for an SAJ inverter.
- Optional: the **Tibber** integration (prices for grid charging), a calendar for absences (e.g. *Local Calendar*), a PV forecast sensor or your own forecast model.
- No Python packages: the Modbus client and all logic use only the Python standard library.

## Installation

**Marketplace (formerly HACS)**
1. Marketplace → ⋮ → *Custom repositories* → add `https://github.com/copperowl-at-dusk/SAJH2StorageHEMS`, type *Integration*.
2. Install *SAJ H2 Storage HEMS* (for betas, choose the beta version when downloading).
3. Restart Home Assistant.

**Manual**: copy `custom_components/ampere_modbus` to `<config>/custom_components/ampere_modbus` and restart.

After an update, reload the browser once and reset the frontend cache in the companion app settings, so the new cards are loaded.

## Setup

Settings → Devices & services → *Add integration* → **SAJ H2 Storage HEMS**. The same fields are available later under *Configure*.

| Field | Meaning | Default |
|---|---|---|
| Name | device name, prefix of the entity names | SAJ H2 |
| IP address, Modbus TCP port, unit id | connection to the inverter | –, 502, 2 |
| Polling interval | seconds between polls | 15 |
| Battery capacity, inverter power | used when the inverter does not report them (capacity from voltage × Ah, rated power) | 16 kWh, 6 kW |
| PV power | PV nominal power; the solar shift's feed-in limit is a percentage of it | 8 kW |
| Read all registers | extended register table (staggered, KiwiGrid-safe) | on |
| **Allow writing** | operation registers may be written | **off** |
| Expert mode | expert registers may be written as well | off |
| **Writes only by administrators** | users without admin rights can see everything but cannot change anything that writes to the inverter; automations are not affected | **on** |
| Tibber home | nickname of the Tibber home (empty = first home) | – |
| PV forecast sensor | optional sensor in kWh (e.g. remaining today) | – |
| Absence calendar | calendar whose events mark absences | – |
| Higher-demand calendar | calendar whose events mark times with more consumption (parties, preparation); the extra factor is learned | – |

The solar forecast has its own steps in the options menu (see below).

The fields *PV feed-in limit*, *Base load*, *Flexible load available*, *Max storage charge power* and *Clipping safety reserve* are stored but not used yet (reserved for later control features). The solar shift uses its own number entity *Solar shift feed-in limit* (default 60 %, 30–100 %).

## Features

### Overview: when, how and why
The card `ampere-overview-card` puts everything on one screen:
- **Now**: what the battery does (charging from the grid or from solar, discharging, idle) and the current reasoning of grid charging and solar shifting.
- **Chart (12 / 24 / 48 h)**: PV, house, battery (+ charge / − discharge) and grid (+ import / − export) in kW, the state of charge below. Grid charge windows and solar brake phases are shaded, decisions are marked. Hover or tap shows the values and the active reason at that time.
- **Earlier periods**: ◀ and ▶ move by one period, the date field jumps to a day, "Now" returns to the live view. For periods without detailed values (Home Assistant keeps them for 10 days by default) the card shows hourly values from the long-term statistics. The same navigation is in the SOH/temperature trend of the battery card (steps of 30 days) and in the backup-reserve and dark-doldrums history of the grid-charge card (steps of 48 h, earlier periods without forecast). The solar card steps day by day through the last 30 days: measured power against the day-ahead forecast of that time and the single providers.
- **Totals for the period**: charged (with the estimated share from the grid), discharged, import, export, PV production.
- **Events with reasons**: every decision is recorded in an activity log (7 days, survives restarts): grid charging started, adjusted or ended (price, threshold, missing energy), the daily solar-shift decision, brake and release with the reason, learning steps, another system taking over, problems, restarts and re-learning.
- **Activity log with three levels of detail** (own tab): level 1 results, level 2 with reasons, level 3 also with every variable and intermediate result of the decision. The automatic target state of charge gives its reason with every change.

New entities: *Activity log* (time of the latest event) and four signed flow sensors *PV power (overview)*, *Battery power (+ charge / − discharge)*, *Grid power (+ import / − export)* and *House consumption*. The curves start with the installation of 2.1, because the flow sensors are recorded from then on.

### Grid charging by price
Charges the battery from the grid when electricity is cheap (prices from the Tibber action `tibber.get_prices`, hourly or 15-minute intervals).

- **Off** · **Price limit** – only intervals at or below your limit · **Automatic** – only intervals that are clearly cheaper than the expensive hours after them: price ≤ 75th percentile of the later prices × efficiency − minimum spread.
- Only as much energy as is missing to the target state of charge is planned, in the cheapest intervals; a PV forecast lowers the target.
- **Planning only by default.** With the switch *Grid charging control* (and *Allow writing*) the running block is written to **charge slot 7** for today's weekday only; slots 1–6 stay untouched. Mask (0x3604), app mode (0x3647) and outside-slot mode (0x365F) are read fresh before every change and restored afterwards and on Home Assistant stop.
- If another system overwrites these values, control switches itself off. No window is set while the inverter clock is off by more than 3 minutes.

**Automatic target, mis-charge and cost criterion** – the target comes from the forecast (the slider becomes the maximum). The integration measures the daily **mis-charge** (charged from the grid at night, PV fed in with a full battery the next day) and adjusts its caution slowly and within limits. With a **feed-in tariff** set it picks the cheapest target: grid charging against later expensive hours and against PV that would otherwise only earn the tariff. Details: [user guide 4.1](docs/guide/user-guide.en.md#41-grid-charging-by-price).

**Predictive charging (optional, switch *Grid charging predictive*)** – instead of filling the gap to the target state of charge *now*, the planner forecasts the state of charge in 15-minute steps up to the end of the known prices:
- consumption per hour of day learned from the long-term statistics (mean of the last 14 days at home, absence days separately) plus the *consumption margin* (default 10 %); PV from the forecast interface, else the mean of the last 7 days; the battery stops at its on-grid discharge limit (0x3644);
- it sees when the battery would run empty and how much would then be bought from the grid;
- neighbouring cheap intervals are valued as a block: a block is charged only if the grid energy it avoids later, at the later prices, is worth more than its cost plus the minimum spread per kWh bought (in *Price limit* mode without spread). Energy left at the end of the known prices counts at the cheapest known price. The target state of charge stays the upper limit; a running window whose end moves by up to 15 minutes is not rewritten.
- Without a learned profile (fewer than 3 complete days) target charging applies and the card says so. The card shows the forecast state of charge with and without the plan and the time the battery would be empty.

**Fill the reserve** (switch *Grid charging fill reserve*, on by default): when the reserve (0x3644) is raised above the state of charge, the missing energy is charged in the cheapest known intervals within *reserve reached within* hours (default 12 h), whatever the price; optional price cap. The window ends as soon as the reserve is reached.

**Hold in cheap hours** (switch *Grid charging hold in cheap hours*, predictive mode, on by default): in cheap intervals the battery keeps its charge and the house runs on the grid, but only if the forecast shows that the stored energy then replaces dearer grid power later. Written as charge window 7 at 1 % power, so it ends in the inverter by itself.

**Traceable thresholds**: each interval has its own "pays off up to" price (75th percentile of the prices *after* it × efficiency − spread). The card draws it as a stepped line, marks intervals below their own threshold and states the criterion at the cheapest coming interval, e.g. "Interval 03:30: 18.5 ct – pays off up to 23.4 ct, 4.9 ct to spare" (the next planned interval, else the one closest to paying off).

### Solar charge shifting
On days with plenty of solar surplus the battery charges slowly in the morning and takes the midday peak – the feed-in peak drops while the battery still gets full. No hourly forecast is needed.

- Shift only if the 7-day day type is *surplus* and the average surplus ≥ 1.5 × free battery capacity.
- Planned release: middle of the learned PV window − 90 min + learned offset, within PV start + 1 h … min(latest release, PV end − 3 h).
- Earlier release when feed-in reaches the feed-in limit, when the battery falls behind, or when grid charging runs.
- Learning: full more than 3 h before PV end → 30 min later next time; not full → 60 min earlier (limit ±180 min).
- With control on, the battery charge power limit 0x364D is set to the brake power during the brake phase and restored afterwards (at most two writes per day).
- Field check: the SAJ protocol does not state which rated value the percentage of 0x364D refers to; the brake power is converted with the inverter's rated power. Compare the brake setting with the measured battery power once.

### Daily balance and absence calendar
Every hour the integration reads Home Assistant's long-term statistics of its own energy counters and builds daily balances – past weeks are available immediately.

- Day = hours with PV ≥ 0.05 kWh (no sunrise tables; season, shading and DST are covered).
- Night need = house load from PV end to the next PV start; solar surplus = feed-in + battery charge in PV hours without grid charging.
- Day type from 7-day means: surplus (≥ 1.5 × night need), tight, deficit, dark doldrums (surplus < 20 % of the night need).
- A day counts as *away* when an event of the absence calendar covers at least half of its night; away days are learned separately.
- **Kept across restarts:** the learned days are stored and shown immediately after a restart; a first evaluation that finds no statistics yet keeps them.

### Re-learn and self-repair
Both learning modules can start over:

- **By hand:** button *Re-learn daily balance* (forget all days, evaluate the statistics again) and *Reset solar shift learning* (clear learned offset, history and today's decision, decide again from the current balance; an active brake is released first, settings stay). Both cards offer the button at the bottom with a confirmation step and show when and how the last re-learn happened.
- **Automatically:** on start the stored learning data is checked (finished days only, plausible energies and times, offset within ±180 min, valid day state). Broken or implausible data is dropped and evaluated again instead of failing; failed or empty evaluations are retried after 5 minutes.

### Backup reserve and forecast input
- Sensor *Backup reserve* (kWh) = (on-grid discharge limit 0x3644 − off-grid limit 0x3645) × capacity, recorded in real time. Preview: when the dark-doldrums probability reaches the threshold (number *Dark-doldrums threshold*, default 50 %), the reserve for 12 hours of the learned night load × 1.2 is shown (preview only, not written yet).
- **Manual reserve** (until the automatic one writes): switch *Backup reserve automatic* off and set *Backup reserve manual* (on-grid discharge limit in %, the card shows the kWh). The integration writes 0x3644 (needs *Allow writing*), checks the SOC rules (> off-grid limit + 5, < charge limit − 5) and writes again after 10 minutes if something else changes the value (doubling intervals up to 6 h if it keeps changing) (switch off the KiwiGrid/EKD HEMS). Switching back to automatic leaves the inverter value as it is.
- An outer control loop can deliver a PV forecast and a dark-doldrums probability (15-minute series, up to two days, valid 36 h):

```yaml
action: ampere_modbus.set_forecast
data:
  start: "2026-12-28T00:00:00+01:00"   # start of the first interval, with time zone
  step_minutes: 15
  pv_kw: [0, 0, 0.3, 1.2]              # mean PV power per interval in kW
  dunkelflaute: [0.2, 0.2, 0.4, 0.7]   # probability per interval, 0 … 1
  source: "my model"
```

With several inverters, `config_entry_id` selects one (default: all). The response lists the accepted values, start and end. From outside Home Assistant: `POST /api/services/ampere_modbus/set_forecast?return_response` with a long-lived access token. Invalid data is rejected with a message naming the field.

Sensors *PV forecast 24 h* (kWh) and *Dark-doldrums probability* (% of the running interval; maxima of 24/48 h and the series in the attributes). Grid charging prefers this PV forecast over the optional forecast sensor.

### Own solar forecast (optional)
The options open as a menu: *Connection, plant and grid charging*, *Solar forecast* and *Add Solcast*. Each part is saved on its own, so the forecast starts with the first source and further sources follow step by step:

1. **Solar forecast**: switch on, enter module tilt and azimuth (0 = south, −90 = east, 90 = west), choose Open-Meteo and/or Forecast.Solar (no account). One source is enough – the forecast works after saving. A last switch enters this forecast in the field *PV forecast sensor* (only a fallback for the 24 h sum; grid charging uses the series directly).
2. **Add Solcast** (optional, later): the assistant names the steps for the free hobbyist account, checks the API key right away and lists the account's rooftops to choose from. An empty key removes Solcast.

Each source shows a **status light**: green = up to date, yellow = not up to date (forecast still reaches ≥ 6 h ahead, last success < 24 h – still used), red = not reachable (not used), grey = off. Only green and yellow sources enter the meta forecast and the weights.

The integration builds its own 48-hour PV forecast, 15-minute steps, and learns how good each source is:

- **Sources** (own requests, no other integration needed): **Open-Meteo** with the DWD ICON models (irradiance on the module plane, no account), **Forecast.Solar** public (no account, today and tomorrow), **Solcast** hobbyist (optional, free account: API key and rooftop site ID, at most 8 requests per day). **Open-Meteo satellite** irradiance serves as the measured reference.
- **Weather error per source**: every forecast is archived with its lead time (0–6 h, 6–24 h, 24–48 h) and compared with the PV energy measured by the integration itself. Errors are taken relative to the clear-sky energy, so winter and summer count alike; memory half-life 21 days.
- **Meta forecast**: each source is corrected by its learned factor, then weighted with 1 / error variance – the most accurate source gets the largest weight. The result has a band P10 … P90.
- **Weighting in detail**: weight = 1 / σ² – a source with half the error counts four times as much. The factor *a* (0.5–1.6) evens out a lasting over- or underestimate; errors are learned separately per lead class, older days count half after 21 days, and a new source starts cautiously with an assumed spread of 20 %. Worked example and all rules: [user guide 4.5](docs/guide/user-guide.en.md#45-solar-forecast), formulas and code references: [SOLAR_FORECAST.md](custom_components/ampere_modbus/SOLAR_FORECAST.md).

  ![Solar forecast: signal flow](docs/images/diagram-solar.en.svg)
- **Plant model**: a Kalman filter compares the measured PV with the satellite irradiance (no forecast error involved) and estimates the **effective peak power** – module power × system losses (inverter, cables, angle of incidence) × satellite bias, not the module rating itself – and, after one year of data, its drift; a shading map by sun position collects the rest. Snow or outages (far too little PV in good sun) are rejected.
- **Hand-over**: the P50 series feeds the forecast interface (`pv_kw`, used by grid charging); predictive grid charging uses the cautious P25. An external `set_forecast` sent within the last 6 hours takes precedence; without source data nothing is handed over.
- Card `ampere-solar-card`: status light per source, meta forecast with band, past forecast (day ahead) against the measurement with the deviation of the shown period, sources, measurement, accuracy per source and lead time, learned peak power. Sensors *Solar forecast 24 h* and *Effective peak power* (recorded, for the long-term trend).
- Privacy: the Home Assistant location goes to the three providers only; the Solcast key stays in the options.

### Inverter clock
The inverter only knows clock times, so its clock matters for charge slots. The clock card shows real time, the extrapolated inverter time and the offset (sensor, recorded), with buttons *Sync inverter time* (needs *Allow writing*) and *Read inverter time*.

### Battery health
Sensor *Battery health* (ok / warning / fault from the BMS fault and warning words) and the battery card: cluster data, state of charge and health, stack values, calculated full cycles, current limits and SOH/temperature trend.

### Register access
All registers of the SAJ H2 protocol are described in [`registers.py`](custom_components/ampere_modbus/registers.py) (address, type, scale, range, tier):

- **op** – operation registers (slots, limits, app mode …): writable with *Allow writing*, translated names.
- **expert** – writable only in expert mode.
- **locked** – never written (communication, protection, grid code, firmware, factory reset).

Every write is range-checked, uses read-modify-write for shared registers and is read back; a mismatch is reported.

## Safety and KiwiGrid/EKD coexistence

- **Writing is off by default.** Disable the KiwiGrid/EKD HEMS before you enable control, otherwise both systems overwrite each other. The integration detects foreign changes and steps back.
- **Only administrators write** (option, default on): registers, grid charging, solar shift, reserve and `set_forecast` refuse changes by users without admin rights; automations and scripts without a user stay allowed. Every write names the user in the log.
- **No write storms**: after an error grid charging, solar shift and reserve wait 5 min, then twice as long up to 2 h; a broken SOC rule is only retried after a change. A write budget of at most 20 writes per register per hour and 150 per day applies on top. Restoring (charge window off, original mode and charge power) is never blocked by the budget.
- **Restart and reload**: stop, unload and reload wait for a running step and then restore (brake, charge window).
- **Answers of the forecast providers** are checked for size and plausibility; a late Modbus answer is never taken as the answer to the next request.
- The proven read blocks of the main values keep the addresses and lengths used since version 1.6; extended blocks are staggered by cycle and bounded by time, so a parallel HEMS keeps its Modbus slot.
- Controllers restore what they changed when Home Assistant stops or the integration unloads; values that another system changed in the meantime are left alone.
- The SOC limits keep two protective rules: charge upper limit > on-grid discharge limit + 5, and on-grid discharge limit > off-grid limit + 5.

**Network security**: Modbus TCP has no authentication – anyone who reaches port 502 can read and, depending on the inverter, write. Keep the inverter in a separate network segment or VLAN, never forward port 502 to the internet, and give access tokens for the `set_forecast` REST call only to the forecast system; revoke them when they are no longer needed.

## Languages and accessibility

- The integration follows the Home Assistant system language; the cards and error messages follow each viewer's profile language. Supported: German, English, Dutch, Simplified Chinese (also used for Traditional Chinese) and Japanese; all others fall back to English.
- Technical names of expert/locked registers and their option values (e.g. app mode "Self-use") stay English, so they match the SAJ protocol; register descriptions are German (from the register table).
- Cards follow Apple's Human Interface Guidelines and WCAG AA, checked during development with an automated audit in light and dark theme: contrast ≥ 4.5:1, text ≥ 11 px, touch targets ≥ 44 px, labelled controls, visible focus, no motion with *reduce motion*.

## Upgrading

**From 1.9.0b3 or older to 1.9.0b4+**: entity ids, recorder history, long-term statistics and stored settings stay unchanged (checked with [`tests/ha_migration_check.py`](tests/ha_migration_check.py)). Only displayed names change (e.g. "App Mode" → "Betriebsart" on a German system); names you set yourself keep priority.

**Breaking:** the mode selects of grid charging and solar shift use the values `off`, `limit`, `auto` instead of "Aus", "Preisgrenze", "Automatisch". Automations, scripts and templates that set or compare the old texts must be changed; a repair issue (Settings → Repairs) names the files that still contain them. The attribute `need_source` of the backup reserve reports `night`/`daily`.

Earlier versions: see [CHANGELOG.md](CHANGELOG.md).

## Troubleshooting

| Message / symptom | Cause and fix |
|---|---|
| "Custom element doesn't exist" | old frontend cache: reload the browser, in the app *Reset frontend cache* |
| Card: "No … sensor found" | integration too old or entity disabled; update and enable the sensor |
| "Tibber integration not found" | install the Tibber integration; set *Tibber home* if you have several |
| "Writing is disabled in the integration options" | enable *Allow writing* under *Configure* |
| "Inverter clock is off by … min" | press *Sync inverter time* |
| "Another system overwrote the settings" | another HEMS or app changed the values – disable its price-based charging |
| "…: wrote …, read back …" | the inverter did not keep the value (another system or a rejected value) |
| "Communication paused after errors" | network or inverter busy; the next successful poll resumes writing |
| Repair issue "old mode texts" | replace "Aus"/"Preisgrenze"/"Automatisch" with `off`/`limit`/`auto` in the listed files |
| Daily balance stays "learning" | needs the recorder and at least 3 complete days of the energy counters; *Re-learn daily balance* evaluates again |
| Learned values look wrong after a change | press *Re-learn daily balance* or *Reset solar shift learning* |
| Temporary read errors in the log | short inverter/network faults; cached values are kept, other blocks continue |

For detailed logs add `custom_components.ampere_modbus: debug` to `logger:` in `configuration.yaml`.

## Development

**Architecture** (`custom_components/ampere_modbus/`)

| Module | Role |
|---|---|
| `modbus_tcp.py` | own Modbus TCP client (functions 0x03, 0x06, 0x10) |
| `core_values.py` | main values: read blocks, conversion, status and fault texts after the SAJ protocol (pure logic) |
| `registers.py` | register table, read blocks, encode/decode, SOC rules |
| `hub.py` | DataUpdateCoordinator: polling, staggered extended blocks, all writes |
| `gridcharge_plan.py` · `gridcharge.py` | grid charging planner (pure) · controller in HA |
| `soc_forecast.py` | state-of-charge forecast and block selection for predictive charging (pure) |
| `shift.py` · `shift_ha.py` | solar shift logic (pure) · controller in HA |
| `balance.py` · `balance_ha.py` | daily balance model (pure) · statistics and calendar in HA |
| `reserve.py` · `reserve_ha.py` | backup reserve and preview |
| `solar_geo.py` · `solar_sources.py` · `solar_learn.py` · `solar_ha.py` | sun position, clear sky, PV model · provider requests and parsing · error statistics, Kalman filter, meta forecast (pure) · solar forecast in HA |
| `flows.py` · `activity.py` | signed energy flows (pure) · activity log and overview sensors |
| `forecast.py` · `forecast_ha.py` | forecast input and the `set_forecast` action |
| `i18n.py` | runtime texts in five languages (Dutch from `tools/lang/nl.json`), language-neutral messages |
| `legacy.py` | upgrade check for old mode texts (repair issue) |
| `www/*.js` | the five cards (no third-party code) |

Pure modules (`*_plan.py`, `shift.py`, `balance.py`, `reserve.py`, `forecast.py`, `registers.py`, `core_values.py`, `modbus_tcp.py`) have no Home Assistant import and are unit-tested directly. Code comments in `custom_components/` are English: a docstring for every function and a comment for every logical step.

**Tests**
- `python -m unittest discover -s tests` – 122 unit tests with a simulated inverter, no Home Assistant needed.
- `tests/ha_migration_check.py` – old vs. new version on the same configuration with recorder (needs a Home Assistant installation); exits non-zero on unexpected changes.

**Translations**: edit [`tools/build_translations.py`](tools/build_translations.py) (entity names, dialogs, action, repair issue) or `i18n.py` (runtime texts), then run `python3 tools/build_translations.py` – it writes `strings.json` and `translations/*.json`.

**Contributing**: issues and pull requests are welcome; see [dev_strategy.md](dev_strategy.md) for principles and roadmap. Development needs Python 3.12+ for the unit tests (no packages) and, for `tests/ha_migration_check.py`, a Home Assistant installation; after changing texts run `python3 tools/build_translations.py`. Please keep the rules above: no third-party libraries, writing off by default, KiwiGrid-safe polling, tests for pure logic, texts in all four languages.

## License and credits

[MIT License](LICENSE); notices of the works used and data sources: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Based on [dboeni/home-assistant-ampere-storage-pro-modbus](https://github.com/dboeni/home-assistant-ampere-storage-pro-modbus); the SOC protective rules follow the community documentation of [stanus74/home-assistant-saj-h2-modbus](https://github.com/stanus74/home-assistant-saj-h2-modbus).

This is a custom integration, not an official product of Home Assistant, SAJ, Ampere German Electric Innovation or Energiekonzepte Deutschland (EKD). Writing to an inverter can change how your plant operates – use it at your own risk and keep writing disabled until you understand the effect.
