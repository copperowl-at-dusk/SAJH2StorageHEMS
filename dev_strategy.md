# Development strategy – SAJ H2 Storage HEMS

Status: 3.6.0 (December 2026; first stable release 3.0.0). This document covers where the integration stands, which rules apply to further development, and what comes next.

## 1. At a glance

| Area | Status |
|---|---|
| Register access (read all, write operation tier, expert/locked tiers) | done |
| Coexistence with an existing KiwiGrid/EKD HEMS (shared Modbus TCP, minimal writes) | done, must stay intact |
| Part 1 – grid charging by price (Tibber, plan / price limit / automatic) | done (1.8.0b1) |
| Part 2a – learned daily balance (night need, solar surplus, day type, absences) | done (1.9.0b1) |
| Part 2b – self-adapting solar charge shifting to the midday peak | done (1.9.0b3), field test FT-19 (0x364D) open |
| Learning survives restarts, manual and automatic re-learn | done (1.9.0b6) |
| Multilingual UI (en/de/zh-Hans/ja), accessibility (Apple HIG, WCAG AA) | done (1.9.0b4–b5); Dutch app and guide done (3.7.0), further languages planned (3.12) |
| Forecast interface `set_forecast` (PV, dark-doldrums probability) | done (1.8.0b1) |
| Overview card and activity log (when, how and why the battery charged) | done (2.1.0b1) |
| Predictive grid charging from a state-of-charge forecast (optional) | done (2.1.0b2), field test FT-08 open |
| Part 3 – backup reserve for dark doldrums (writing 0x3644) | manual reserve done (2.2.0b2); automatic writing **next** |
| Learning progress for every learner, user guide DE/EN/ZH with in-app help | done (2.2.0b2) |
| Inverter feedback (grid/island, app mode, written limits confirmed) | done (2.2.0b3) |
| Hardening (safe restore, backoff, write budget, admin-only writes, input checks) | done (2.3.0b1) |
| Fill a raised reserve, hold the charge in cheap hours, higher-demand calendar | done (2.4.0b1), field tests FT-10 … FT-18, FT-22 open |
| Whole-system card, own dashboard created by the integration, own icon | done (2.4.0b2–b4) |
| Main sensors written anew from the SAJ protocol (independent of the original dboeni code) | done (2.5.0b1); setup only through the wizard, host check (2.5.0b2) |
| Status and time for every SOC limit in the inverter feedback | done (3.0.0) |
| History browsing in all charts (arrows, date field, long-term statistics) | done (3.1.0) |
| Status symbols for every limit, backup mode switch, automatic target state of charge | done (3.2.0) |
| SOC forecast over at least 36 h with reserved PV storage; clearer source status | done (3.2.1–3.2.4) |
| Wall display dashboard (Shelly Wall Display), full-screen pages | done (3.3.0); refinement planned (3.11) |
| One type scale for all cards (Apple HIG text styles), wider house picture | done (3.4.0) |
| Activity log tab with three levels of detail; reason for every change of the automatic target | done (3.5.0) |
| Grid charging without contradicting PV: mis-charge figure, learned caution, cost criterion with feed-in tariff | done (3.6.0), field test open |
| Migration tool for history and references after a reinstall | done (`tools/migrate_entity_ids.py`) |
| Remaining independence from dboeni: connection handling in `hub.py` | planned (3.9), next development step |
| Own price forecast beyond the known prices (+48 h) with offline fallback | done (3.10.0), use in the plan optional after 14 days of proven quality; field check open |
| Charging power per interval (power shaping: full power in the cheapest interval, equal prices share) | done (3.11.0), switchable, default on |
| Outer forecast loop: own self-adapting solar forecast (3 sources, meta forecast, Kalman plant model) | done (2.2.0b1); residual analysis and neural correction done (3.9.0), field check open |
| MiSpeL shadow balance of the battery (information only) and battery never into the grid | done (3.9.0); billing-grade MiSpeL only with direct marketing and calibrated meters |
| §14a EnWG controllable consumption device | planned (3.5), signal through EEBUS (3.8) |
| EEBUS interface (control box: LPC/LPP, heartbeat, failsafe) | planned (3.8); test counterpart ControlBox-Emulation |
| MiSpeL (BNetzA rules on market integration of storage: mixed grid and PV energy in the battery) | planned |
| Replacement of the KiwiGrid/EKD HEMS | goal |

## 2. Principles

1. **Own implementation only.** No third-party libraries (Modbus TCP, planning and learning are written in-house). This keeps the code patchable and reduces the number of failure sources.
2. **Safety before function.** Every write function starts in *plan only*. Control needs its own switch **and** writing enabled in the options. Original register values are read first and restored afterwards. SOC protection rules are checked before every write.
3. **Few writes.** A setting is written only when its value changes, at most a few times a day, never in a minute cycle. This protects the inverter's flash memory and keeps a parallel HEMS undisturbed.
4. **Coexistence.** The integration must keep running in parallel with an existing HEMS on the same Modbus TCP port until the old HEMS is switched off.
5. **Learn from measured data, not from assumptions.** Day and night come from actual PV production, consumption comes from Home Assistant's long-term statistics. The integration needs no hourly forecast. The battery buffers forecast errors.
6. **Grid-friendly.** The solar shift caps feed-in at a self-chosen limit (default 60 % of PV power), even where 100 % would be allowed.
7. **Migration without breakage.** Entity IDs, units, state classes and recorder history stay stable. A migration check (`tests/ha_migration_check.py`) runs before every release. Breaking changes get a repair issue instead of silent changes.
8. **Privacy.** Plant-specific data (serial numbers, accounts, measurement logs) never goes into the public repository. Screenshots use demo data.
9. **Quality gates per release.**
   - unit tests
   - migration check
   - a Home Assistant smoke test in all languages
   - an independent review, and an accessibility audit of the cards
   - code comments in English: a docstring per function, a comment per logical step

## 3. Roadmap

### 3.1 Part 3 – automatic backup reserve for dark doldrums

Manual reserve, backup mode and the preview are done; open is the automatic writing of 0x3644.

**Goal**
During dark doldrums, the battery keeps enough energy to supply the house for at least 12 hours.

**How it works**
- **Need for 12 h:** learned night consumption per hour × 12 h × 1.2. The calculation uses a high quantile instead of the mean, and absence days have their own need.
- **Reserve SOC** = off-grid limit + need 12 h / usable capacity × 100.
  - It is capped by the SOC rules: charge upper limit > on-grid discharge limit + 5, and on-grid discharge limit > off-grid limit + 5.
  - The integration writes this value to the **on-grid discharge limit 0x3644**. Energy below it stays in the battery for a grid outage. Grid charging fills above the reserve when needed.
- **Trigger:** the dark-doldrums probability from the forecast interface reaches the threshold (default 50 %). Afterwards the value goes back to normal.
- **Safeguards:**
  - plan only by default
  - original value saved and restored
  - at most two writes a day
  - the change must survive a restart

**Done when**
- the preview card and the written register match
- the original value is restored after every event
- the migration check and the field test pass

### 3.2 Field checks

The full catalogue of open field tests (FT-01 … FT-25) with steps and expected results is in [Appendix A of the user guide](docs/guide/user-guide.en.md#12-appendix-a--field-tests-open-tests). Results are reported by test ID.

**Solar shift brake (0x364D)**
- Find out which rated value the percentage refers to.
- Compare the set brake power once with the measured battery power.
- Adjust the conversion if needed.

**Night grid charging**
- Evaluate the first nights with control switched on:
  - Was the planned window used?
  - Was the target SOC reached?
  - Were the original slot settings restored?
  - Did the parallel HEMS stay undisturbed?

### 3.3 Solar forecast – residual analysis and neural correction

The own solar forecast (3 sources, meta forecast with band, Kalman plant model, shading map) is done and
delivers the PV series to grid charging and the forecast interface. Open:
- residual analysis with hints on systematic errors (time of day, season, sun position);
- a small neural correction after about 60 days of data, with its own learning progress, classified in the AI chapter.

### 3.4 Own price forecast beyond the known prices (+48 h)

**Goal**
Extend the known Tibber prices with a synthetic day-ahead price, up to about +48 h. The plan then sees expensive hours that are not yet published and keeps energy for them.

**Why**
The day-ahead auction closes at 12:00 CET and publishes around 13:00. So prices are known at most about 35 h ahead, before 13:00 only until midnight.

**How**
- Inputs: German wind, solar and load forecasts as they were known 48 h earlier (no look-ahead in training), plus a running price level for fuel and CO2.
- Training data: archived weather forecasts with lead days 1–7 (Open-Meteo Previous Runs, most models from January 2024), the realised day-ahead prices, and the Tibber price as spot × 1.19 plus fixed surcharges. Time-variable grid fees (§14a module 3) are handled separately.
- Model: small neural network (or gradient boosting as a benchmark), quarter-hour output with an uncertainty band. Its learning progress is shown like the other learners.
- Comparison: published price forecasts as a benchmark.

**Use in the plan (cautious)**
- Synthetic prices only decide not to empty the battery too early, and not to charge expensively when the forecast is clearly cheaper later.
- Grid charging is never started on synthetic prices alone.
- Known prices always win.

**Done when**
- The forecast error (MAE) after 30 days in the field is better than "tomorrow like today".
- In a backtest the plan with synthetic prices saves money compared to the plan without them.

**Status (3.10.0)**
- Built as pure logic (`price_model.py`) with a thin Home Assistant layer (`price_ha.py`). Instead of a neural network a nearest-neighbour model (K = 25) on hour, day type, wind, sun and temperature; spot → tariff as a learned line a + b·spot (default 18 ct + 1.19 × spot).
- Three levels, best available first: weather model (internet, ≥ 14 training days) → own tariff prices of the last 28 days, same hour and day type (half-life 10 days) → "tomorrow like today". The two fallbacks need no internet; after a fetch error the next try is 1 h later.
- Output P10 / P50 / P90 per hour up to +48 h. The plan uses P10 after the known prices only with the switch on and when the prequential check shows ≥ 14 days and an MAE below "tomorrow like today". Grid charging stays limited to intervals with a known price; estimated hours only raise the value of stored energy.
- Data: Energy-Charts (Fraunhofer ISE; licence per bidding zone, taken from `license_info` of the answer and shown in the card; the Bundesnetzagentur is reviewing the licensing of wholesale prices) and Open-Meteo (CC BY 4.0, credit with link), 10 fixed places in Germany, no data of the home sent. The archive of the historical forecast API starts around 2022; 90 training days are well inside.
- Open: field check of the error after 30 days, backtest of the savings, quarter-hour output.

### 3.5 §14a EnWG – controllable consumption device

**Goal**
Since 2024 the grid operator may temporarily reduce the grid draw of controllable consumption devices (including batteries charging from the grid), but not below a guaranteed minimum power. The integration must react to this correctly.

**Steps**
1. Receive a control signal: control box through EEBUS (3.8), smart meter gateway or a Home Assistant entity.
2. Cap the grid-side charge power of the battery to the permitted minimum while the signal is active.
3. Record every control event: start, end and effective power, as evidence.
4. Give §14a priority over price- and solar-based strategies.

### 3.6 MiSpeL – market integration of storage (Federal Network Agency)

**Goal**
Track grid energy and own PV energy in the battery separately. This is the basis for correct accounting when stored grid energy is fed back.

**Steps**
1. Energy accounting per source: PV charge, grid charge, discharge to the house, discharge to the grid.
2. Report the measured values as sensors and long-term statistics.
3. Coordinate with grid charging, so that fed-back grid energy is accounted for correctly.

### 3.7 HEMS replacement

When Parts 3, §14a and MiSpeL are field-proven, the integration takes over all functions of the existing HEMS:
- the energy flow display
- the control functions
- grid charging
- the reserve

After that, the old HEMS can be switched off. Until then, coexistence (principle 4) stays mandatory.

### 3.8 EEBUS interface (control box)

**Goal**
The integration acts as the EEBUS counterpart of a control box (Steuerbox). It receives the limits of the grid operator and turns them into limits for the battery: consumption limits (§14a EnWG) and production limits (§9 EEG).

**How it works**
- **Role:** controllable system with the use cases LPC (limitation of power consumption) and LPP (limitation of power production).
- **Stack:** SHIP (TLS, discovery in the local network, WebSocket) and SPINE (data model), written in pure Python without third-party libraries, like the Modbus client.
- **Sign conventions:**
  - consumption limit positive in W
  - production limit negative or 0
  - failsafe value of the production limit positive
- **Heartbeat and failsafe:**
  - heartbeat at most every 60 s
  - failsafe after 120 s without heartbeat; it lasts 2–24 h
  - after a failsafe, the device needs a heartbeat first, then a new limit
- **Pairing:** in the setup wizard (SKI, trust both sides), no YAML.
- **Effect on the battery:** grid charge power is capped while a consumption limit is active (with the guaranteed minimum power of §14a). Feed-in is capped while a production limit is active. Every event goes into the activity log as evidence.

**Steps**
1. SHIP connection, pairing in the wizard, heartbeat.
2. LPC: receive limits, failsafe, effect on grid charging.
3. LPP: production limit, effect on feed-in (0x365A/0x3650).
4. Tests against the own reference control box (ControlBox-Emulation) and, if available, against a real control box.

**Rules**
- No texts, schemas, examples or test tables from the EEBUS documents go into the public repository; only own code and references to document, version and section.
- §14a and EEBUS limits have priority over price and solar strategies.

### 3.9 Independence from the original code (dboeni)

**Status (3.0.0):** 47 distinct short lines are still the same as in the original integration (15 of them imports). Main sensors, status and fault texts, read functions, YAML schema, host check and class names are written anew.

**What remains**

| Part | Where | Plan |
|---|---|---|
| Connection handling (close, reconnect, locks, error message) | `hub.py` | write anew after the runtime test of 3.0.0 (see steps below), with the same before/after check (snapshot, migration check), coexistence with other Modbus clients must stay intact |
| Home Assistant patterns (imports, `async_show_form`, `super().__init__`, …) | everywhere | stay: the same in every integration |
| Domain `ampere_modbus` | everywhere | stays: a change would break every installation. The own icon (`brand/`) replaces the brands icon from Home Assistant 2026.3 |
| Sensor keys (`batterypercent`, `dailypvgeneration`, …) | sensors | stay: entity IDs and history depend on them; technical identifiers |
| Credit (`LICENSE`, `THIRD_PARTY_NOTICES.md`, README) | docs | stays: earlier versions contain the code; credit for the start |

**Steps for `hub.py` (next development session)**
1. Record the behaviour of 3.0.0 at runtime: reconnects, timeouts, read errors, coexistence with the KiwiGrid/EKD HEMS (log and field tests).
2. Write the connection layer anew in its own module: one connection object with open, close, reconnect with backoff, one lock for reads and writes, own error texts in `i18n`.
3. `hub.py` keeps only scheduling, read steps and writes; it calls the new connection layer.
4. Check before and after: snapshot (all entities and values), migration check (entity IDs, history), write tests, 24 h runtime next to the HEMS.
5. Measure the overlap with the original again; update `THIRD_PARTY_NOTICES.md` and this section.

**Done when** only imports, Home Assistant patterns, the domain and the sensor keys are left in common.

### 3.11 Wall display refinement

The wall display dashboard (3.3.0) shows five full-screen pages. Open: tune pages and operation on the
Shelly Wall Display itself (header space, tap targets, which values matter at the wall).

### 3.12 Further languages

**Why:** SAJ sells the H2 mainly through its subsidiaries in Germany, the Netherlands, Belgium, Italy, Spain, the UK and Australia. English and German cover only part of them. (SAJ publishes no installed base per country; the order below follows its subsidiaries and focus markets.)

**How:** every language beyond the four inline ones is a catalogue `tools/lang/<code>.json` (English text → translation). `tools/build_translations.py` writes from it the Home Assistant translation file, `i18n_extra.py` (runtime messages) and a generated block in each card text table; `tools/i18n_catalog.py --check <code>` lists missing entries, and a unit test fails on gaps. The guide is a translated `docs/guide/user-guide.<code>.md`; `tools/build_docs.py` builds help page, diagrams and house picture.

| Stage | Language | App | Guide |
|---|---|---|---|
| 1 | Dutch (nl, also Flemish) | done (3.7.0) | done (3.7.0, chapters 1–11; field tests link to English) |
| 1 | Italian (it) | planned | planned |
| 1 | Spanish (es) | planned | planned |
| 2 | French (fr, Belgium) | planned | later |
| 2 | Portuguese (pt-BR) | planned | later |
| 2 | Polish (pl) | planned | – |

Japanese stays in the app; no Japanese guide. Swedish, Vietnamese, Thai and Urdu: English is enough.

**Done when (per language):** catalogue complete (`--check` passes), cards rendered at 390 px without overflow, guide anchors checked, a native speaker has reviewed the texts.

### 3.13 Domain migration without "Ampere"

**Why:** the project is aligned with the SAJ hardware. 3.9.0 renamed cards (`custom:saj-…-card`), dashboard addresses (`/saj-pv`, `/saj-wall`), internal classes and log texts; the old card types and addresses stay as aliases. Still named "Ampere": the domain `ampere_modbus` (config entry, entity and unique IDs, actions, events, paths `/ampere_modbus/…`), the dashboard storage files and the marker attributes `ampere_*` the cards look for.

**How:** a new domain with a migration step that moves the config entry, entities, history and statistics; a repair issue for automations that still call old actions; snapshot and dry run on a copy first. Last step: remove the 3.9.0 aliases.

### Open follow-ups of finished items
- Field tests for 3.2–3.6: backup mode on/off (also during a charge window), automatic target against a fixed target, status symbols, mis-charge figure and caution over several weeks.
- AI chapter (Appendix B, EU AI Act): independent check against the original texts, then EN/ZH; add the automatic target (search over plan runs) and the learned caution (bounded statistical adjustment) as rule-based automation, not AI.
- PDF manuals DE/EN/ZH from the updated user guides.

## 4. Release process

1. Every change goes in a branch, then a pull request (description in English), then a review, then a merge into `main`.
2. The version in `manifest.json` equals the release tag (PEP 440, for example `2.0.0` or `2.1.0b1`). Betas are published as pre-releases in the Marketplace.
3. Before each release:
   - unit tests
   - `node --check` on all cards
   - `tools/build_translations.py`
   - migration check against the previous release
   - update the changelog
4. Documentation in English, German, Simplified Chinese and Dutch with screenshots in each language. The UI is in English, German, Simplified Chinese, Japanese and Dutch; other languages get English. Texts of further languages live in `tools/lang/<code>.json` (see 3.12).
