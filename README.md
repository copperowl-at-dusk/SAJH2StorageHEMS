[![hacs_badge](https://img.shields.io/badge/HACS-Default-orange.svg)](https://github.com/custom-components/hacs)

Ampere Storage Pro Modbus (Enhanced)

Home Assistant custom component for locally reading data from
Ampere Storage Pro (Energiekonzepte Deutschland / SAJ HS2 / SAJ H2) inverters via Modbus TCP.

This repository is a hardened and extended branch of the original project:
https://github.com/dboeni/home-assistant-ampere-storage-pro-modbus￼

⸻

Release 1.7 – own Modbus stack and complete register map

* No third-party libraries anymore: pymodbus was replaced by an own Modbus TCP client (`modbus_tcp.py`, Python standard library only). `manifest.json` has no requirements.
* Complete SAJ H2 register map as data (`registers.py`): control area 0x3604–0x367C, commands 0x8015–0x8020, realtime 0x4000–0x4176, device info 0x8F00, BMS/pack info 0x8E00, BMS block 0xA000–0xA037 (all 4 battery modules), meters A/B.
* New entities: number, select, time (charge/discharge slots) and button (clear fault, sync inverter time, restart).
* Writing is OFF by default. Options: "Read all registers", "Allow writing" (operation registers), "Expert mode". Protection, grid-code, communication, wiring, firmware and factory-reset registers are locked and never written.
* Every write is range checked, uses read-modify-write for shared registers (slot weekdays/power), and is verified by reading back. A mismatch is reported, e.g. when another EMS (KiwiGrid) overwrites the value.
* KiwiGrid coexistence unchanged: the proven read blocks run exactly as in 1.6. New blocks are polled staggered (about 1 min / 5 min / on change of the settings counter 0x401B) with their own time budget; unsupported blocks are switched off automatically.
* Tests: `python -m unittest discover -s tests` (simulated inverter, no Home Assistant needed).

Disable the KiwiGrid/EKD HEMS before enabling writes, otherwise both systems overwrite each other.

⸻

Languages (from 1.9.0b4)

The integration follows the Home Assistant system language (Settings → System → General): German, English, Simplified Chinese and Japanese; every other language falls back to English. This covers the setup and options dialogs, entity names and states, the `set_forecast` action, all runtime messages (plan texts, warnings, errors) and the dashboard cards (texts, number, date and time formats).

* Operation registers (charge/discharge slots, limits, app mode …) have translated names. Expert and locked registers and the extended register sensors keep the technical English name of the SAJ protocol, so they can be matched with the protocol document; their option values (e.g. app mode "Self-use") stay English as well.
* Translations live in one table, [`tools/build_translations.py`](tools/build_translations.py), which generates `strings.json` and `translations/*.json`; runtime messages are in `custom_components/ampere_modbus/i18n.py`.

Accessibility (from 1.9.0b4)

The cards follow Apple's Human Interface Guidelines (accessibility, widgets) and WCAG AA, checked automatically in light and dark theme:

* Text contrast ≥ 4.5:1: text on filled accent surfaces (headers, active buttons) uses a darker shade of the theme's primary colour; labels, chart ticks and status texts are mixed towards the text colour.
* Text ≥ 11 px (chart ticks were 10 px), touch targets ≥ 44 px (mode buttons, sliders, control rows).
* Status is never shown by colour alone (dot/pill always carries a text), buttons expose `aria-pressed`, sliders carry their label, keyboard focus is visible, and transitions are switched off when the system asks for reduced motion.
* Card-picker descriptions start with a verb and are localized.

Upgrade notes 1.9.0b3 → 1.9.0b4/b5

* Entity ids, recorder history, long-term statistics, units and stored settings stay unchanged (checked with `tests/ha_migration_check.py`: old and new version on the same configuration with recorder). Only displayed names change, e.g. "App Mode" → "Betriebsart" on a German system; names you set yourself in Home Assistant keep priority.
* Breaking: the mode selects "Grid charging mode" and "Solar shift mode" now use the option values `off`, `limit`, `auto` (shown translated). Automations, scripts or templates that set or compare the old German texts ("Aus", "Preisgrenze", "Automatisch") must be changed to these values. The cards already use them. From 1.9.0b5 the integration looks for such configuration on start (YAML files in the configuration folder and dashboards) and shows a repair issue under Settings → Repairs naming the files; nothing is changed automatically.
* The attribute `need_source` of the backup reserve sensor now reports `night` or `daily` instead of a German text.
* Traditional Chinese systems get the Simplified Chinese texts (also for entity names).

⸻

Dashboard and cards

A complete dashboard ("PV Anlage") is maintained in [`dashboards/pv-anlage.yaml`](dashboards/pv-anlage.yaml). Paste it into the raw configuration editor of an empty dashboard; it is updated whenever cards change. Screenshots use demo data.

| Card | Desktop | Phone |
|---|---|---|
| Grid charging `ampere-grid-charge-card` | ![](docs/images/grid-charge-card-desktop.png) | ![](docs/images/grid-charge-card-phone.png) |
| Solar charge shifting `ampere-shift-card` | ![](docs/images/shift-card-desktop.png) | ![](docs/images/shift-card-phone.png) |
| Daily balance `ampere-balance-card` | ![](docs/images/balance-card-desktop.png) | ![](docs/images/balance-card-phone.png) |
| Battery health `ampere-battery-card` | ![](docs/images/battery-card-desktop.png) | ![](docs/images/battery-card-phone.png) |
| Inverter clock `ampere-clock-card` | ![](docs/images/clock-card-desktop.png) | ![](docs/images/clock-card-phone.png) |

⸻

Solar charge shifting (from 1.9.0b3)

On days with plenty of solar surplus the battery charges slowly in the morning and takes the midday peak, which lowers the feed-in peak into the grid while the battery still gets full. No hourly forecast is needed: the decision uses the learned daily balance, protection rules run every minute.

* Shift today only if the 7-day day type is "surplus" and the average solar surplus ≥ 1.5 × the free battery capacity.
* Planned release of full charging power: middle of the learned PV window − 90 min + learned offset, limited to PV start + 1 h … min(latest release, PV end − 3 h).
* Earlier release when feed-in reaches the feed-in limit (default 60 % of PV nominal power), when the battery falls behind (free capacity > remaining time × half the max. charge power), or when grid charging runs. Once released, it stays released for the day.
* Learning: if the battery was full more than 3 h before PV end on a shifted day, release 30 min later next time; if it did not get full, 60 min earlier (±180 min). Days released early by a protection rule do not change the offset.
* Field check needed: the SAJ protocol does not state which rated value the percentage of 0x364D refers to; the brake power is converted with the inverter's rated power. Compare the brake setting with the measured battery power once. Feed-in detection uses the internal CT (0x40A1) with the grid direction flag.
* Switching mode or control off during the brake phase restores the limit and counts as the day's release; learning only uses days that were actually braked and released by time.
* Planning only by default. With the switch "Solarverschiebung Steuerung" (and "Allow writing") the battery charge power limit 0x364D is set to the brake power during the brake phase and restored to the previous value afterwards – at most two writes per day, restored on Home Assistant stop.

⸻

Battery health card (from 1.7.0b4)

The integration ships its own dashboard card, loaded automatically (no third-party code). From 1.8.0b2 the cards are added as dashboard resources (Settings → Dashboards → Resources) on start, because cards loaded via `extra_module_url` may not appear since Home Assistant 2026.8; for dashboards in YAML mode the old way is used:

```yaml
type: custom:ampere-battery-card
# optional:
# entity: sensor.<name>_battery_health
# title: Battery cluster
# history_days: 30
```

It shows the battery cluster (count, BMS type and versions), real-time status, health state from the BMS fault/warning words, SOC and SOH, stack values, calculated full cycles, current limits, and a SOH/temperature trend. Data comes from the new sensor "Battery Health".

⸻

Daily balance – learning model (from 1.9.0b1)

```yaml
type: custom:ampere-balance-card
# optional: days: 21
```

The integration analyses Home Assistant's long-term statistics of the existing energy sensors every hour (PV generation, grid import/export, battery charge/discharge, state of charge) and builds a daily balance. Past weeks are available immediately; nothing is written to the inverter.

* Day = hours with PV generation ≥ 0.05 kWh (no sunrise/sunset tables needed; location, season, shading and DST are covered automatically).
* Night need = house consumption from the end of PV generation to its start next day (house load = PV + import + discharge − export − charge).
* Solar surplus = export + battery charge during PV hours, without the part charged from the grid.
* The load formula includes inverter losses and standby consumption (a few percent), which errs on the safe side for the reserve. Hours with implausible counter jumps (> 20 kWh/h) discard the day; DST nights are counted correctly.
* Day type from the 7-day averages: surplus (≥ 1.5 × night need), tight, deficit, dark doldrums (surplus < 20 % of night need).
* Absence calendar (option, e.g. a Local Calendar "Abwesenheiten"): a day counts as away when an event covers at least half of its night. Away days are learned separately (own night need) and do not distort the normal averages; the card shows them greyed out.
* "Battery full" counts only within PV hours (night grid charging does not count).
* Sensors "Tagesbilanz" (type), "Nachtbedarf" and "Solarüberschuss" (kWh, recorded). The backup reserve preview uses the learned night consumption per hour × 12 h × 1.2.

⸻

Inverter clock card (from 1.8.0b3)

```yaml
type: custom:ampere-clock-card
```

Shows the real time and the inverter clock (extrapolated from the last read), the offset (sensor "Inverter Clock Offset", recorded), and buttons to sync the time (needs "Allow writing") and to read it immediately (button "Read Inverter Time"). After syncing, the time is read back automatically. The clock register is now read every minute, and slow register blocks are read at least every 6 minutes even when Modbus cycles take longer than the scan interval.

⸻

Grid charging by price (from 1.8.0b1)

Charges the battery from the grid when electricity is cheap. Prices come from the Home Assistant Tibber integration (action `tibber.get_prices`, hourly or 15-minute prices). No price data is stored in the database.

* Modes: **Off**, **Price limit** (only intervals at or below your limit) and **Automatic** (only intervals that are clearly cheaper than the expensive hours: price ≤ 75th percentile of the coming prices × round-trip efficiency − minimum spread).
* The planner computes the missing energy to the target state of charge and picks only as many of the cheapest intervals as needed. An optional PV forecast sensor (kWh, set in the options) lowers the target.
* **Planning only by default.** The switch "Grid charging control" applies the plan on the inverter, and only if "Allow writing" is enabled in the options. It then sets charge slot 7 (slots 1–6 stay untouched) for the running block, enables it in 0x3604, sets time mode (0x3647 = 1) with self-use outside the slots (0x365F = 1). Afterwards everything is restored to the values read before.
* Safety: slot 7 is written for today's weekday only and ends at its end time even if Home Assistant fails; on Home Assistant stop everything is restored. Mask, app mode and outside-slot mode are read fresh before every change, and only values still set by the integration are restored. If another EMS overwrites them, control switches itself off. No charge window is set if the inverter clock deviates by more than 3 minutes.
* Disable price-based charging in the Ampere.IQ app before you turn on control, otherwise two systems control the battery.

```yaml
type: custom:ampere-grid-charge-card
# optional:
# entity: sensor.<name>_netzladen_plan
# title: Grid charging
# hours: 36
```

Forecast input for an outer control loop (from 1.8.0b1)

An external forecast model can deliver a PV forecast and a dark-doldrums ("Dunkelflaute") probability as time series (default 15 minutes, up to two days) with the action `ampere_modbus.set_forecast`. Both series are independent, survive restarts and expire after 36 hours.

```yaml
action: ampere_modbus.set_forecast
data:
  start: "2026-12-28T00:00:00+01:00"   # start of the first interval, with time zone
  step_minutes: 15
  pv_kw: [0, 0, 0.3, 1.2]              # mean PV power per interval in kW
  dunkelflaute: [0.2, 0.2, 0.4, 0.7]   # probability per interval, 0 … 1
  source: "my model"
```

From outside Home Assistant: `POST /api/services/ampere_modbus/set_forecast?return_response` with a long-lived access token. Sensors: "PV-Prognose 24 h" (kWh) and "Dunkelflaute-Wahrscheinlichkeit" (% maximum of the next 48 h); the full series are in the attributes `points` (not recorded). Grid charging prefers this PV forecast over the optional forecast sensor.

Backup reserve and dark-doldrums history (from 1.8.0b1): the sensor "Backup-Reserve" records the real-time reserve in kWh ((on-grid discharge limit 0x3644 − off-grid limit 0x3645) × capacity); the sensor "Dunkelflaute-Wahrscheinlichkeit" records the probability of the running interval. The grid charging card shows both: measured history (default 48 h) as solid lines and the forecast ahead as dashed lines. The reserve preview uses the 12-hour need (average daily consumption of the last days × 12/24 × 1.2) whenever the probability exceeds the threshold "Dunkelflaute-Schwelle" (default 50 %). This is a preview only; the reserve is not written yet.

⸻

Overview

This version focuses on stability, robustness and extended functionality,
especially for parallel Modbus operation, for example together with KiwiGrid HEMS.

Release 1.6 adds the finalized first-stage BMS battery stack readout, improves realtime register polling stability and extends the integration lifecycle handling in __init__.py so stale Home Assistant devices can be removed from the device registry.

⸻

Key Improvements (Release 1.6)

1. Finalized BMS Battery Stack Readout

Release 1.6 adds first-stage BMS health monitoring for SAJ H2 / HS2 based storage systems.

The integration now reads the SAJ BMS peripheral register block for the reported battery stack:

0xA000–0xA011

This range includes:

* battery module / stack count
* battery capacity in Ah
* available battery capacity
* battery online mask
* battery stack SOC
* battery stack SOH
* battery stack voltage
* battery stack current
* battery stack temperature
* battery stack cycle count

The tested SAJ/BMS setup reports the connected storage as one battery stack.
Therefore, Release 1.6 intentionally exposes one consolidated battery stack instead of separate Battery 2–4 entities.

2. Battery Health Sensors

Added Home Assistant sensor entities for the reported battery stack:

* Battery Module Count
* Battery Capacity Ah
* Battery Available Capacity
* Battery Online Mask
* Battery Stack SOC
* Battery Stack SOH
* Battery Stack Voltage
* Battery Stack Current
* Battery Stack Temperature
* Battery Stack Cycles

The raw coordinator keys are:

battery_module_count
battery_capacity_ah
battery_available_capacity
battery_online_mask
battery_1_soc
battery_1_soh
battery_1_voltage
battery_1_current
battery_1_temperature
battery_1_cycles

Battery Stack values keep the internal battery_1_* keys for compatibility with the first BMS implementation.

3. Removed Battery 2–4 Sensor Definitions

Earlier development versions exposed Battery 2–4 sensor definitions.

Release 1.6 removes these definitions because the tested inverter/BMS combination exposes the connected storage as one reported battery stack.

Removed sensor groups:

* Battery 2 SOC / SOH / voltage / current / temperature / cycles
* Battery 3 SOC / SOH / voltage / current / temperature / cycles
* Battery 4 SOC / SOH / voltage / current / temperature / cycles

This avoids unavailable, misleading or stale entities on systems that expose only one battery stack.

4. Invalid BMS Register Handling

Invalid raw BMS register values are filtered safely.

The following values are treated as unavailable:

0xFFFF
0x7FFF
None

This prevents invalid BMS values from being exposed as numeric Home Assistant sensor states.

5. Reduced BMS Modbus Read Size

The BMS readout was reduced from the earlier multi-module range:

0xA000–0xA023

to the single reported stack range:

0xA000–0xA011

This reduces Modbus traffic and avoids reading unused module registers.

6. Realtime Register Polling Split

The realtime polling was split into smaller stable blocks.

Previous behavior:

Read one large block from 0x4069 with count 60

With conservative chunking, this produced a second read around:

0x4087

Some SAJ H2 devices can return invalid Modbus responses when reading across model-dependent reserved register areas.

Release 1.6 now reads two smaller blocks:

0x4069–0x4079
0x4095–0x40A7

This keeps the existing sensor keys unchanged while avoiding unstable reads across reserved or model-dependent register gaps.

7. Device Registry Cleanup Support

Release 1.6 extends __init__.py with Home Assistant device removal support.

The integration now implements:

async_remove_config_entry_device()

This allows Home Assistant to remove stale devices from the device registry after earlier device_info mappings or sensor layout changes.

This is relevant when old devices remain visible under:

Settings → Devices & Services → Integration → Devices

For example, after consolidating the BMS readout to one reported battery stack.

Without this hook, Home Assistant may still show old integration devices but not offer a working remove option in the UI.

8. Config Entry Removal Cleanup

The integration now includes explicit config entry removal cleanup.

When a config entry is removed, the integration:

* shuts down the Modbus hub
* closes the Modbus connection
* removes runtime data from hass.data
* cleans up the domain data container when no entries remain

This improves lifecycle behavior during removal, reloads and stale config entry cleanup.

9. Fixes

* Fixed an indentation issue in the BMS health readout method
* Fixed stale runtime cleanup paths during setup failures
* Added cleaner removal handling for obsolete devices
* Added async_remove_config_entry_device() in __init__.py so stale devices can be removed from the Home Assistant UI

⸻

Key Improvements (Release 1.3)

1. Hardened Modbus Communication

* Reduced Modbus read chunk size from 60 to 30 registers
* Added pacing between Modbus requests
* Enforced one active Modbus transaction at a time
* Improved handling of invalid Modbus responses
* Hard reconnect after:
    * Modbus I/O errors
    * timeouts
    * cancelled requests
    * disconnected client states
* Reduced risk of mixed or stale Modbus transactions

2. Partial Update Handling

The integration no longer fails the complete update cycle when only one read block fails.

Instead:

* valid read blocks are still processed
* cached values remain available
* temporary failures are logged without invalidating all entities
* Home Assistant entities remain more stable during short inverter communication faults

This is especially relevant when the inverter is accessed by multiple clients, such as Home Assistant and a HEMS system.

3. Improved Connection Lifecycle

* Explicit connection creation and teardown
* Clean socket reset after protocol or transport errors
* Safer shutdown behavior during Home Assistant reloads and restarts
* Added async_shutdown() support in the hub
* Prevents dangling Modbus tasks during unload or shutdown

4. Hardened Config Entry Lifecycle

* Hub data is now stored by entry.entry_id instead of the user-visible entry name
* Prevents lookup failures after entry renames
* Avoids collisions between entries with identical names
* Initial Modbus refresh failures are handled as ConfigEntryNotReady
* Home Assistant can retry setup cleanly after temporary inverter unavailability
* Failed setup attempts now clean up hub state properly
* Platform setup failures trigger a clean rollback

5. Hardened Sensor Platform

* Sensors now resolve the hub by config entry ID
* Stable device identifiers based on config entry ID
* Stable unique IDs based on domain, entry ID and sensor key
* Defensive setup handling if hub data is missing
* Invalid values such as unknown, unavailable or empty strings are suppressed
* Numeric sensors remain numeric
* Invalid non-numeric values for numeric sensors are returned as None
* Improved availability handling based on coordinator state

6. Hardened Binary Sensor Platform

* Binary sensors now resolve the hub by config entry ID
* Stable device identifiers based on config entry ID
* Stable unique IDs based on domain, entry ID and binary sensor key
* Defensive handling of missing coordinator data
* Explicit boolean values are preferred where available
* devicestatus_raw is used as compatibility fallback
* Invalid, missing or non-integer device status values return None

7. Reduced Log Noise

* Repeated polling suspension countdown messages are now logged at debug level
* Temporary block failures are handled more gracefully
* Error logs are now more focused on actionable Modbus failures

⸻

Key Improvements (Release 1.2)

1. Modbus Stability & Anti-Freeze

* Strict connection lifecycle with explicit connect and close
* No uncontrolled reconnect loops
* Automatic reconnect on failures
* Suspend window after repeated errors to prevent overload loops
* Stable long-term operation without manual restarts

2. Safe Modbus Communication

* Automatic register chunking
* Fully compliant with Modbus limits of max. 125 registers per request
* Eliminates read errors for large register blocks
* Controlled timing between requests

3. Parallel Operation (KiwiGrid HEMS)

* Optimized polling behavior to reduce bus contention
* Prevents Modbus freezes under multiple clients
* Stable operation with Home Assistant and KiwiGrid HEMS in parallel

4. Extended Energy Metrics

Added full grid energy statistics:

* Grid Import (FeedIn):
    * Daily
    * Monthly
    * Yearly
    * Total
* Grid Export (Sell):
    * Daily
    * Monthly
    * Yearly
    * Total

Registers: 0x4167 – 0x4175
Data type: UInt32
Scale: 0.01 kWh

5. AC Grid Measurements

* Voltage L1 / L2 / L3
* Grid frequency

Additional logic:

* Plausibility checks using valid grid ranges
* Automatic fallback to last valid values
* Prevents corrupted Home Assistant statistics from short invalid inverter readings

6. Operation Mode Detection

* Raw device status: devicestatus_raw
* Binary sensors:
    * Island Mode / off-grid
    * Grid Mode / grid-connected

Mapping:

* 0x4004 == 3 → Island Mode
* 0x4004 == 4 → Grid Mode

7. Improved Error Handling

* Strict response validation
* Retry with backoff
* Clean connection reset on failure
* Detailed diagnostic logging

⸻

Features

* Setup via Home Assistant UI
* Configurable:
    * Host
    * Port
    * Slave ID / Unit ID
    * Scan interval
* Efficient block-based register reading
* Conservative Modbus chunking for improved inverter compatibility
* Binary sensors for system state:
    * Grid Mode
    * Island Mode
* Extended energy statistics:
    * PV generation
    * Battery charge / discharge
    * Grid import / export
* AC grid measurements:
    * L1 / L2 / L3 voltage
    * Grid frequency
* BMS battery stack diagnostics:
    * battery module / stack count
    * battery capacity in Ah
    * available battery capacity
    * battery online mask
    * battery stack SOC
    * battery stack SOH
    * battery stack voltage
    * battery stack current
    * battery stack temperature
    * battery stack cycle count
* Cached last-good values for selected measurements
* Partial update tolerance during temporary Modbus faults
* Stable long-term operation with parallel Modbus clients
* Stale device removal support through Home Assistant device registry handling

⸻

Installation

This custom component can be installed in two ways.

1. Installation via HACS

* Install HACS: https://hacs.xyz/docs/setup/download/￼
* Add this repository as a custom integration:
    1. Open HACS → Integrations
    2. Click the 3-dot menu → Custom repositories
    3. Add this repository URL
    4. Select Integration
* Install the integration via HACS
* Restart Home Assistant
* Go to Settings → Devices & Services
* Click Add Integration
* Search for Ampere Storage Pro Modbus

2. Manual Installation

Copy the folder:

custom_components/ampere_modbus

into:

<config_dir>/custom_components/ampere_modbus/

Then:

* Restart Home Assistant
* Add integration via UI:
    * Settings → Devices & Services → Add Integration
    * Search for Ampere Storage Pro Modbus

⸻

Upgrade Notes for Release 1.6

Release 1.6 changes the BMS battery sensor layout.

Earlier development versions may have created Battery 2–4 entities.
Release 1.6 removes Battery 2–4 sensor definitions and exposes only the reported battery stack.

After upgrade, old Battery 2–4 entities may remain in Home Assistant’s entity registry as stale or unavailable entities.

Release 1.6 also updates the integration lifecycle handling in __init__.py.

The integration now explicitly supports stale device removal through Home Assistant’s device registry API. This helps remove old devices that were created by previous device_info mappings and are no longer used by the current sensor layout.

Recommended after upgrade:

* restart Home Assistant once
* check the integration under Settings → Devices & Services
* verify that the new Battery Stack sensors report valid values
* remove old unavailable Battery 2–4 entities from the entity registry
* remove old stale devices from the device registry if Home Assistant still shows them
* monitor logs for recurring Modbus read failures

Relevant old entity names may include:

Battery 2 SOC
Battery 2 SOH
Battery 2 Voltage
Battery 2 Current
Battery 2 Temperature
Battery 2 Cycles
Battery 3 SOC
Battery 3 SOH
Battery 3 Voltage
Battery 3 Current
Battery 3 Temperature
Battery 3 Cycles
Battery 4 SOC
Battery 4 SOH
Battery 4 Voltage
Battery 4 Current
Battery 4 Temperature
Battery 4 Cycles

If a stale device remains visible under the integration page, open the device and use the device menu to remove it. Release 1.6 explicitly allows stale device removal through Home Assistant’s device registry handling.

If removal is still not offered, first remove or disable stale entities assigned to that device and restart Home Assistant.

⸻

Upgrade Notes for Release 1.3

Release 1.3 changes how entities and devices are internally identified.

The integration now uses the Home Assistant config entry ID instead of the user-visible integration name for:

* hub lookup
* device identifiers
* sensor unique IDs
* binary sensor unique IDs

This is technically more robust, but existing entities may be recreated after the update.

If duplicate entities appear:

* verify that the new entities receive valid data
* remove old disabled or orphaned entities from the Home Assistant entity registry
* update dashboards, automations or statistics references if entity IDs changed

Recommended after upgrade:

* restart Home Assistant once
* check the integration under Settings → Devices & Services
* monitor logs for recurring Modbus read failures
* verify energy sensors in the Energy Dashboard

⸻

Notes

* Optimized for SAJ HS2 / SAJ H2 / Ampere Storage Pro systems
* Parallel Modbus operation, for example with KiwiGrid HEMS, is explicitly considered
* Short invalid grid readings from the inverter are filtered automatically
* The BMS readout currently exposes raw battery stack values only
* Derived battery diagnostics such as aggregated health status, SOH trend, SOC spread, voltage spread and temperature spread are not included yet
* The integration is more tolerant of temporary Modbus failures, but persistent failures still indicate an underlying network, inverter, gateway or competing-client issue

⸻

Troubleshooting

Temporary Modbus read failures

Occasional messages such as Modbus read block failed can occur if the inverter is temporarily busy or another client is polling at the same time.

Release 1.6 keeps cached values and continues processing other valid read blocks.

Invalid realtime read around 0x4087

Older versions could produce errors similar to:

Invalid Modbus response from address 0x4087

Release 1.6 avoids this by splitting realtime polling into smaller stable blocks and avoiding reads across reserved or model-dependent register gaps.

Missing Battery 2–4 sensors

This is expected in Release 1.6.

The tested SAJ/BMS setup reports the connected storage as one battery stack.
Therefore, the integration exposes Battery Stack values instead of Battery 2–4 module values.

Check these sensors instead:

Battery Module Count
Battery Online Mask
Battery Stack SOC
Battery Stack SOH
Battery Stack Voltage
Battery Stack Current
Battery Stack Temperature
Battery Stack Cycles

Stale Battery 2–4 entities after upgrade

Home Assistant may keep old entities in the entity registry even if the integration no longer creates them.

Remove them manually under:

Settings → Devices & Services → Entities

Search for:

Battery 2
Battery 3
Battery 4
battery_2
battery_3
battery_4

Then remove stale, unavailable or disabled entities after confirming that the new Battery Stack sensors work correctly.

Stale device remains visible

If an old device remains visible under the integration page, open the device and use the device menu to remove it.

Release 1.6 extends __init__.py with explicit device removal support by implementing:

async_remove_config_entry_device()

This allows Home Assistant to remove stale devices from the device registry when they are no longer created by the current integration code.

If the device still cannot be removed, first remove all stale entities assigned to that device, then restart Home Assistant and try again.

Repeated connection failures

If connection failures persist, check:

* inverter IP address
* Modbus TCP port
* Unit ID / Slave ID
* network stability
* Wi-Fi signal quality, if applicable
* whether another system is polling the inverter too aggressively

Possible mitigation:

* increase the scan interval
* reduce Modbus traffic from other clients
* ensure that the inverter has a stable LAN connection

Duplicate entities after upgrade

Release 1.3 introduced more stable unique IDs.
Release 1.6 changes the BMS sensor layout.

Home Assistant may therefore retain old entities.

Remove old orphaned entities only after confirming that the new entities work correctly.

⸻

Future Improvements

* HACS default repository integration
* Writable control parameters, for example power limits
* Battery diagnostics and battery health metrics
* Derived BMS health indicators:
    * SOH trend
    * SOC spread
    * voltage spread
    * temperature spread
    * aggregated battery health status
* Battery control and load shifting support
* Extended diagnostics and monitoring
* Optional configuration for Modbus chunk size and request pacing
* Optional support for installations that expose multiple BMS modules separately

⸻

Disclaimer

This is a custom integration and not officially supported by Home Assistant.
Use at your own risk in production environments.

⸻
