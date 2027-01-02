# Changelog

All notable changes of SAJ H2 Storage HEMS. Versions with `b` are betas (pre-releases in the Marketplace).

## 3.16.0 – signal analysis: forecast against actual per system, 180 days

- New signal archive (`signals.py`, `signals_ha.py`): per quarter hour the actual values (PV, house, battery, grid, state of charge, tariff price, grid share), the forecasts as they stood 24 h, 6 h and 1 h before (PV and price with 10–90 % range at 24 h, house, state of charge, planned grid charging) and the controller states (plan state, learned correction, price quality and use, level correction, automatic target, reserve, caution, solar shift, day type, absence). 180 days, UTC days of 96 values, saved at most every 15 min. On first start the actual values are filled in once from the HA statistics (5-minute values of the last days, hourly before) and the own tariff history.
- Sensor *Signal archive* (days stored) and WebSocket `ampere_modbus/signal_series` (read only, ≤ 31 days, optional current forecast up to the horizon).
- New card `custom:saj-signal-card` 1.0.0 and dashboard tab *Signal analysis*: groups solar, house, price, battery and grid, solar shift and balance; time series actual against the three leads (switchable), current forecast after now, status bars; 1/3/7/30 days; ◀ ▶, date and swipe between now − 180 days and now + horizon; "now" as red vertical line; tap readout; mean error and bias per lead for the visible period.
- User guides: section 4.10.

## 3.15.0 – AI chapter (EU AI Act) and PDF manuals

- User guides DE/EN/NL/ZH: new Appendix C "Artificial intelligence and the EU AI Act" (as amended by Regulation (EU) 2026/1744). Two components count as AI (learned solar correction, weather model of the price forecast); everything else is rule-based automation or simple statistics. Exemptions: free open-source licence (Art. 2(12)), private use (Art. 2(10)); not high-risk (Annex III point 2, not a safety component). Checked independently against EUR-Lex and the Commission guidelines C(2025) 5053.
- `tools/build_pdf.py`: builds the user guides as PDF (pandoc + Chromium via playwright, fallback wkhtmltopdf); output in `build/pdf/` (not committed, for release assets). Page header and numbers, working internal links including the log variables.
- Guides show version 3.15.0.

## 3.14.4 – price forecast: live quality check restarts when the model changed

- The live quality check kept the comparisons of the model before 3.13.0 (without level correction and the new feature). With three such days it vetoed the backtest, so the card stayed at "checked on 3 of 14 days · does not count in the plan". The store now has `quality_version`; on a change (and on every forced retraining) the old comparisons are dropped once and the live check starts again. The backtest can approve at once.
- Log entry *Price forecast quality check starts again* with `removed_checks`; overview card 1.6.2.

## 3.14.3 – state-of-charge chart with room for its labels, groups on all dashboards

- Price chart back to its earlier height (190 px phones, 220 px wide).
- State-of-charge forecast: 190 px instead of 112 px; title above the chart; y labels 0/25/50/75/100; target labels under their lines and never on top of each other; "empty at" at the foot of its line. Legend complete: with plan and without grid charging as line swatches ("same as plan" when both coincide), automatic target, set maximum, PV band, "battery empty without grid charging".
- All dashboards: related content forms groups divided by a hairline and spacing (Apple HIG): grid charging (plan, reason, switches, sliders, writing, reserve, learning, footer), overview and log tab, solar shift, daily balance, solar forecast, inverter clock, house.
- Grid-charge card 1.10.0, overview card 1.6.1.

## 3.14.2 – price chart: one continuous threshold line, taller chart, complete legend

- One orange line: solid where the deciding threshold exists, dotted from there on (last hour of the known prices and the estimated hours), joined by a vertical step – no second dotted line over the known intervals any more.
- Chart 260 px high on phones (300 px wide screens), five y labels; the 10–90 % band is cut at the top when it reaches more than 30 % above everything else, so prices and lines keep their room (tap shows the full range).
- Legend lists exactly what is drawn: price, planned charging, reserve, hold, below threshold, price limit, solid and dotted threshold, estimate middle (dashed line), range (with "cut at the top"), now, tapped hour.
- Grid-charge card 1.9.0.

## 3.14.1 – continuous "pays off up to" line also without the estimate in the plan

- 3.14.0 drew the dotted continuation only when the estimate counts in the plan; in the field the quality check was not yet passed, so nothing changed. Now the plan also gets the estimates for display only (`show_est_slots`, never used to decide) and computes the line with the estimate over the known intervals (`show_thresholds`) and the estimated hours.
- Grid-charge card 1.8.1: while the estimate does not count, a dotted line runs without a break over known and estimated hours next to the solid decision line; legend *pays off up to with estimate (not in the plan)*; tap readout “with estimate …”.

## 3.14.0 – activity log: filter, search, 180 days; threshold line over the estimate

- Activity log keeps 180 days (was 7; at most 20 000 entries). The sensor still carries the last 3 days; the log card loads older periods through the new WebSocket command `ampere_modbus/activity_events` (read only, at most 31 days per request).
- Log tab (overview card 1.6.0): periods 12 h, 24 h, 48 h, 7 days, 30 days; ◀ and the date field go back 180 days; filter *All / Grid charging / Solar / System / Warnings* (remembered by the browser); search field over title, reason and variables.
- Grid charging: while the price estimate counts in the plan, estimated hours also get a "pays off up to" threshold (display only); every known interval now has its threshold up to the end. Grid-charge card 1.8.0 continues the orange line as a dotted line over the estimated hours and shows the threshold in the tap readout.

## 3.13.1 – activity log: planned charging power per block

- New log entry *Charging power planned*: every charging block with start–end, kW, kWh from the grid and average price (level 2 as text, level 3 as `power_plan`). Logged when the blocks change; power-only changes at most every 15 minutes; only while *Adapt power* is on.
- *Grid charging started / adjusted* now also carries `power_plan`.
- Overview card 1.5.3.

## 3.13.0 – price forecast: level correction, tariff relation learned at once, holiday season

Field observation: the estimate after the known prices sat about 8–12 ct above the known night prices – a steady offset, not a wrong daily shape.

- **Level correction:** the weather model also estimates the last 36 known hours; the median of real own price minus estimate (from 12 hours, capped at ±15 ct) is added to the model's estimates after the known prices. It covers a tariff offset not yet learned and a shift of the price level since the learned days. Shown in the card ("weather model, level −8.3 ct") and logged (*Price forecast: level adjusted*, `level_offset_ct`, `level_hours`, `tariff_a`, `tariff_b`).
- **Tariff relation learned at once:** spot prices of yesterday … tomorrow are fetched with the weather every 3 h (Energy-Charts, else SMARD), so hours with both the spot and the own tariff price exist right away; before, the relation stayed at the default 18 ct + 1.19 × spot.
- **New feature "reduced demand":** 24 Dec – 1 Jan and bridge days (a workday between a public holiday and the weekend). The model learns again once after the update (about six portions, logged as *Price forecast learns again*).
- Grid charging card 1.7.3, overview card 1.5.2, guides DE/EN/ZH/NL, inventory of log variables.

## 3.12.0 – backtest of the price forecast on the learned days

- **Backtest:** after training, the weather model is tested on the last 30 learned days as if each day had been estimated in advance (only samples at least two days older are used), against "tomorrow like today". Errors are on the spot price, converted with the learned tariff slope. Computed once per newly learned day, off the event loop (about 0.5 s for 90 days).
- **Approval:** the estimate may count in the plan when the live check is proven (14 days, better than "like today") **or** the backtest is proven (≥ 14 test days, better) and the live check does not contradict it; from 3 live days on, a worse live result withdraws the backtest approval. New attributes `quality_basis`, `quality_veto`, `backtest_days`, `backtest_mae_ct`, `backtest_mae_base_ct`, `backtest_ok`.
- The backtest approval feeds only estimates of the weather model into the plan; the veto counts only live errors of the model (fallback estimates equal the baseline and are ignored). Errors now record their source. With too few learned days the backtest is cleared; a failing backtest never stops the forecast.
- **Activity log:** new entry *Price forecast: backtest* (first result and every change), *quality changed* names the basis (`basis`, `bt_days`, `veto`).
- **Grid charging card 1.7.2:** "quality check" instead of "learning"; "checked on 2 of 14 days"; shows the backtest result and a veto.
- Guides DE/EN/ZH/NL: how the two checks work; inventory of level-3 variables extended.

## 3.11.2 – activity log for price forecast and power shaping, SMARD as fallback

- **Activity log (three levels)** now records the price forecast: internet data missing (with step, error type and next try) and available again, every trained portion, a change of the estimate level (weather model / own prices / like today), proven or lost quality, switch changes, and the switch to SMARD. Entries are written only on a change, not on every retry.
- **Grid charging log:** start and change of a window carry the power shaping (`kw`, `kw_max`, `kw_min`, `shaped`, `next_kw`) and, when the power was lowered, the reason at level 2; switching *Adapt power* on or off is logged.
- **Spot prices:** Energy-Charts gets 60 s; if it still fails, the prices come from **SMARD** of the Bundesnetzagentur (CC BY 4.0, “Bundesnetzagentur | SMARD.de”), shown in the credit line.
- Level-3 variables added to the inventory in all guides (Appendix B): `error`, `retry_at`, `trained_days`, `tariff_pairs`, `hours`, `source`, `spot_source`, `ok`, `mae_ct`, `mae_base_ct`, `use_in_plan`, `kw_max`, `kw_min`, `shaped`, `next_kw`, `key`.
- Overview card 1.5.0: titles and short numbers for the new entries.

## 3.11.1 – price forecast: robust internet fetch and a readable reason

- **Training data in portions of 15 days** instead of 90 days in one request; every finished portion is kept, so a failed request no longer throws away the whole first training. The archive request of Open-Meteo gets 60 s instead of 25 s.
- **Readable error:** `last_error` names the step (Open-Meteo forecast, Energy-Charts prices, Open-Meteo history) and the error type; a timeout used to leave it empty.
- The weather forecast is kept when only the training fails.
- **Grid charging card 1.7.1:** below the estimate line the reason and the next try are shown while the internet data is not available.

## 3.11.0 – charging power per interval (power shaping)

- **New switch *Grid charging adapt power*** (default on): *Grid charging power* becomes the maximum. The cheapest interval of a charging block charges at full power; intervals at about the same price (within 0.5 ct/kWh) share the rest of the energy evenly, rounded up to 0.5 kW, later intervals first (shorter time at a high state of charge), never below 20 % of the rated power. A block may grow into neighbouring intervals at the same price that pay off as well.
- Energy only moves inside a block, so the state of charge at the end of every block stays as planned – also in predictive charging.
- The running window is written with its own power; a power change starts a new window, changes below 10 points of the rated power are not written (no write storms).
- **Grid charging card 1.7.0:** switch row with the current power; the tap readout shows the planned power per interval; the charging power slider is labelled as the maximum.
- Background: lower current means less heat and fewer losses; for LFP ageing the time spent full and warm counts far more than charging power up to about 0.5 C.

## 3.10.2 – price estimate visible, with band, and values on tap

- **Grid charging card 1.6.4:** the price chart now shows at least 24 h of estimate after the last known price (at most 48 h from now). Before, the chart ended 36 h ahead, so after tomorrow's prices were published (about 35 h known) almost no estimate was visible. With the longer span the time axis labels every 6 h.
- **Learning state under *Use price forecast in the plan*** (card 1.6.4): always shown, also while the switch is off: days checked out of 14 with the likely ready date, the error so far against "like today", and once proven "ready – switching on makes sense now"; if 14 days are reached but the estimate is not better, it says to wait.
- **Values on tap:** tapping (or clicking) the price chart marks the hour and shows its values above the chart: known price, planned or holding, "pays off up to"; for estimated hours the middle value and the range. Before, values only appeared as hover tooltips, which phones and tablets do not show.
- **Band always shown:** the fallback "like today" had no band (10 %, middle and 90 % were the same), so only the dashed line was visible. It now takes the range of the same hour over the known days of the last week, and every estimate has a minimum band of ±8 % (at least 1 ct/kWh). The cautious value used by the plan gets lower by that, never higher. The band is drawn stronger.

## 3.10.1 – price forecast switches in the grid charging card

- **Grid charging card 1.6.1:** the switches *Price forecast from the internet* and *Use price forecast in the plan* are now in the card below *Predictive charging* (while predictive charging is on), each with its state in words; until the quality is proven the plan switch says so and shows the learning progress.
- The card also refreshes when the price forecast or one of its switches changes.

## 3.10.0 – own price forecast beyond the known prices

- **New sensor *Price forecast*:** estimates the prices for up to 48 h after the last known price, per hour with a cautious (10 %), middle and high (90 %) value.
- **Three levels with fallback:** weather model (spot price from wind, sun, temperature, day type and hour, converted with the learned tariff relation; needs the internet and 14 days of training data) → own tariff prices of the last 28 days at the same hour and day type → "tomorrow like today". Without the internet the forecast carries on with the own prices and tries again after 1 h.
- **Two switches:** *Price forecast from the internet* (default on) and *Use price forecast in the plan* (default off). The plan uses the estimate only if the switch is on and the forecast has been closer than "tomorrow like today" on at least 14 days. It then values the hours after the known prices at the cautious estimate, so the battery can stay full before dear hours that are not yet published. Grid charging still happens only in intervals with a known price.
- **Grid charging card 1.6.0** shows the estimate dashed with the 10–90 % band, the source, the quality and whether it counts in the plan, plus the data credit.
- Data sources: Energy-Charts.info (Fraunhofer ISE; the card shows the licence text Energy-Charts sends for the bidding zone) and Open-Meteo.com (CC BY 4.0, credited with a link).

## 3.9.5 – minimum charge on the grid and off-grid

- **Two new expert settings:** *Minimum charge on the grid* (0x3644) and *Minimum charge off-grid* (0x3645), 10–80 %, written to the inverter while expert mode is unlocked.
- **At least 10 %:** the integration never writes a discharge limit below 10 % (0x3644 and 0x3645; 0x3645 at most 80 % as in the SAJ app).
- **Reserve:** the calculated and the manual reserve never go below the on-grid minimum; a lower manual reserve is raised. The reserve counts from the off-grid limit.
- **Grid charging card 1.5.0** shows both minimums; the manual reserve slider starts at the minimum.

## 3.9.4 – expert dashboard shows battery limits and off-grid, shadow balance tolerance

- **Shadow balance tolerance:** the zero-export control overshoots briefly on load steps. Simultaneous export and discharge up to 0.1 kW per poll now counts as "of which within tolerance" (new row and counter) instead of "battery into the grid". The warning appears only if a day has more than 0.1 kWh **and** more than 1 % of its discharge from the battery into the grid. All three values are options. The card shows how often and how long battery energy went into the grid today. The balance is recounted once from the history (also after a change of the deadband).

- The expert dashboard has a section **"Read only – battery limits and off-grid"** with the battery limits (0x3652–0x3659, 0x3664/0x3665) and the off-grid registers (0x3668–0x366A), each with register and current value. They are shown before unlocking too and cannot be changed there.
- These sensors are enabled automatically (also the off-grid ones that started disabled); a sensor the user disabled stays disabled.

## 3.9.3 – battery limits and off-grid read only, plausibility check

- **Battery limits read only:** 0x3652–0x3659 and 0x3664/0x3665 are listed for lead-acid in the SAJ protocol, but the SAJ app uses them as the limits of high-voltage lithium batteries too (cut-off and charge voltages, low-voltage warning, current limits, capacity, float/equalize voltage). They are now shown as sensors with the app's names and ranges (180–620 V, 0–50 A, 0–1000 Ah) and can no longer be written, not even in expert mode.
- **Off-grid registers read only:** 0x3668–0x366A are shown as raw values. The protocol gives no meaning for 0/1, and an ASP 10KW-3P-X E2 reports 0 / 0 V / 0 Hz while backup (UPS) is on in the SAJ app. Backup is switched in the SAJ app.
- **PV/MPPT parameters removed:** PV start and cut-off voltage, MPPT voltage range and scan interval (0x3678–0x367C) are no longer part of the integration; they belong to the PV string design and the installer.
- **Plausibility check for expert settings:** a register whose read value is outside the documented range is shown as "most likely not used by this device" and is not written.
- Entities of the former number/select controls of these registers become unavailable after the update and can be deleted.

## 3.9.2 – expert settings visible

- **Expert dashboard shows the settings:** the expert entities started disabled, so the card found none and only showed the hint. They are now enabled automatically while expert mode is on and hidden again when it is off (entities a user disabled stay disabled); the card's hint explains the steps.

## 3.9.1 – shadow balance right away

- **History replayed once:** on the first start the shadow balance is rebuilt from the history Home Assistant has recorded for the integration's signed battery and grid power (default 10 days, at poll resolution); held values are bridged, unavailable times are skipped. Without history it counts from the update on.
- **Live figures:** card and counters move at every poll; the running quarter hour is counted right away (before, they changed only at :00, :15, :30, :45).
- **New counter** "House supplied with stored PV energy (shadow balance)".
- **Expert password asked only when needed:** the options no longer ask for it on every save. It is set once when expert mode is switched on for the first time, stays stored when expert mode is switched off (so switching off and on cannot be used to set a new one), and can be changed only with the current password (option "Change expert password"; wrong attempts count towards the 15-minute pause). Forgotten: remove the integration and set it up again.
- **Options saved again with expert mode on:** before, every save went through the password step, so closing it lost all changes (for example the inverter nominal power stayed at 6 kW).
- **All power options in kW:** base load, flexible load, max. storage charge power and clipping reserve are entered in kW (stored as before; existing values are converted).
- **Notice for the expert dashboard:** when it is created, a notification links to `/saj-expert`.
- User guide (DE/EN/ZH/NL) 4.9 and 5.1 updated.

## 3.9.0 – solar residuals and learned correction (R06), battery shadow balance (R07), battery never into the grid

- **Settings of the grid operator need a confirmation:** max. grid draw 0x364F (§ 14a EnWG), max. feed-in 0x3650 and the feed-in limit 0x365A–0x365C (§ 9 EEG or grid connection agreement) stay adjustable, but when a person changes one, a warning says the value must match the agreement with the grid operator; the value is written only when it is set again within 2 minutes. Every change is logged (event `grid_setting`) and shown as a notification.
- **Expert mode with password:** switching expert mode on in the wizard or the options asks for a password (at least 8 characters, stored only as a salted PBKDF2 hash). Device settings (voltages, MPPT, lead-acid, off-grid output, restart, clearing the fault history) are writable only after entering it in the new dashboard **"Expert"** (`/saj-expert`, administrators only, card `custom:saj-expert-card`) or with the action `ampere_modbus.unlock_expert`; the unlock lasts 15 minutes, a restart locks again, 5 wrong attempts pause it for 15 minutes, automations cannot unlock. Events `expert_unlock`, `expert_unlock_failed`, `expert_lock`.
- **New names without "Ampere":** the cards are now `custom:saj-…-card` (files `saj-…-card.js`), the dashboards are at `/saj-pv` and `/saj-wall`. Nothing breaks: the old card types `custom:ampere-…-card` stay defined, old resource entries are replaced, old file paths still serve the cards, the old addresses `/ampere-pv` and `/ampere-wall` stay as hidden aliases, and the card types in the integration's own dashboards are renamed – also in layouts changed by hand. Internal class names, comments and log messages no longer say "Ampere". The integration domain `ampere_modbus` stays for now (roadmap R11).
- **Battery never into the grid:** settings that could discharge the battery into the grid are removed from the integration; as app mode only self-use, time mode and backup are written. Grid charging does not start while the inverter reports another mode. Entities of the removed settings become unavailable after the update and can be deleted.
- **Battery shadow balance (information only, R07):** grid and PV energy in the battery kept apart from the inverter's measurements. Only simultaneous flows are assigned at every poll (grid import first to battery charging, export first to battery discharge); a mixed pool scaled to the measured content. Rows include PV fed into the grid (export − battery into the grid). New sensor "Battery grid share (shadow balance)" and five energy counters for the long-term statistics; section in the daily balance card (today / month / year, check "battery did not feed the grid", feed-in against 500 kWh/kWp). Not for billing: MiSpeL applies only in direct marketing and needs calibrated meters.

- **Residual analysis:** every finished quarter hour compares the day-ahead forecast (P50, without correction) with the measured PV, in % of clear-sky energy, by time of day, sun elevation, month, sky and temperature (memory 60 days). The solar card lists systematic deviations (at least 30 values, ≥ 5 %, more than two standard errors).
- **Effective power in % of the rated power** in the plant tile (spots losses such as soiling or ageing).
- **Learned correction:** a small in-house neural network (8 inputs, 8 hidden units, replay of recent quarters) learns the remaining error. It is scored before each learning step and used only after 60 days and while it cuts the mean error by at least 3 %; limited to ±30 % of clear-sky energy. Switch in the solar options ("Learned correction of the forecast", on by default). Activity log events "Solar forecast correction active / off" with `days`, `mae_raw_pct`, `mae_nn_pct`.
- Learning progress: "Residual analysis" (30 days) and "Learned correction" (60 days).
- User guide (DE/EN/ZH/NL) 4.5, 5.1, 6 and Appendix B updated.

## 3.8.0 – log variables explained

- **Inventory of the activity-log variables:** new Appendix B in the user guide (DE/EN/ZH/NL) explains every variable that level 3 of the activity log shows as `name = value` – meaning, unit and the events that carry it. Each row has its own anchor (`#v-<name>`).
- **Variable names link to the guide:** in the activity log card (level 3) every name opens its row in Appendix B.
- **Tables reference the variables:** the tables of intermediate quantities and outputs (2.2) and of the entities you operate (5.2) have a new column "In the log".
- Single source `tools/log_variables.py`; `tools/build_docs.py` writes the table into every guide. A unit test fails if the code logs a variable that is not listed.
- Guides: version line updated.

## 3.7.0 – Dutch

- **Dutch (Nederlands)** in the whole app: setup and options dialogs, entity names, error and activity-log messages, all nine cards, dashboard titles and the house picture. Dutch and Flemish (`nl`, `nl-BE`) profiles get it automatically; numbers use a decimal comma.
- **Dutch user guide** (chapters 1–11, in-app help page with diagrams); the field tests link to the English appendix.
- **Further languages made simple:** each language is a catalogue `tools/lang/<code>.json` (English text → translation). `tools/build_translations.py` generates the translation file, the runtime texts (`i18n_extra.py`) and the card texts; `tools/i18n_catalog.py --check <code>` lists gaps, a unit test fails on them.
- Roadmap: new section 3.12 "Further languages" (next: Italian and Spanish, then French, Portuguese (Brazil), Polish).
- Guides: the wall display item moved into the outlook list where it belongs.

## 3.6.0 – grid charging without contradicting PV

- **Mis-charge figure per day:** grid energy charged into the battery overnight (12:00 to 12:00) that the next day's PV then had to push to the grid because the battery was full (SOC ≥ 98 %). Shown for the last 14 days in the grid charging card ("from grid", "PV when full", "mis-charge"), together with grid draw on an empty battery.
- **Learned caution** (switch "Grid charging learn caution", on by default): judged once per finished day, in fixed steps of 0.1 between 0.4 and 1.0. Repeated mis-charges with no empty battery make the plan less cautious (smaller consumption margin, PV forecast between P25 and P50); an empty battery makes it more cautious again. Every change goes into the activity log with its reason.
- **Cost criterion:** new setting "Grid charging feed-in tariff" (ct/kWh). When it is set, the automatic target picks the cheapest target among those that cover the need: grid price against the PV that would be exported for the feed-in tariff. The reason in the activity log names both costs.
- The state-of-charge forecast now counts PV that cannot be stored because the battery is full.
- The automatic target is computed at most every 15 minutes or when its inputs change; its run time is shown at level 3 of the activity log.
- Solar forecast: learning and the forecast band use the same learned clear-sky basis.
- User guide DE/EN/ZH and in-app help updated (grid charging, backup mode, activity log tab, wall display, readability). Roadmap cleaned up.

## 3.5.0 – activity log with reasons and three levels of detail

- **Own tab "Activity log"** (last tab of the PV dashboard). The overview tab no longer lists the events.
- **Three levels of detail**, chosen with three buttons and remembered per browser: level 1 results (what happened, with its key figures), level 2 results and the reason, level 3 additionally the state data – every variable and intermediate result of the algorithm that led to the decision, as name = value. Period 12/24/48 h and the date navigation as on the overview.
- **Reason for the automatic target state of charge:** each change of the automatic target is logged with a short reason in plain language, for example "With this target the forecast shows the battery lasting without expensive grid power until PV refills it (PV forecast 7.6 kWh); higher would only take room the sun can fill. At 65 % another 1.4 kWh would come from the grid at expensive times." Four cases: battery already at the maximum, forecast covered, charging higher would not help, only the maximum covers the forecast. Level 3 shows the numbers behind it (state of charge, maximum, grid energy at expensive times with the target, with the maximum and one step lower, PV forecast, capacity). This makes the rule traceable, in line with the transparency aims of the EU AI Act (the integration itself is rule-based automation, not an AI system).

## 3.4.0 – readable on every screen

- **One type scale for all cards**, after the text styles of Apple's Human Interface Guidelines: body text 16 px (Callout), secondary text 15 px (Subhead), chart labels, legends and notes 13 px (Footnote, nothing smaller), card titles 20 px (Title 3), key figures 22 px (Title 2), clock 28 px (Title 1). Before, many labels were 10–12 px.
- **Whole system picture:** the house uses almost the whole width; all labels in the picture are about three sizes larger (labels 20 px, line tags 16 px, live values 20 px, in the 1200 px wide drawing); lines rerouted so they cross no text; three windows on the upper floor, a second window right of the door. The plan text under the picture is a little smaller (15 px).
- **Grid charging card:** the forecast chart of the state of charge is taller, and the labels "at most" and "automatic target" no longer overlap.
- **Labels inside charts** get a thin rim in the card colour, so a curve or line running behind a label no longer cuts through the text.

## 3.3.0 – wall display dashboard

- **New dashboard "Wanddisplay"** (sidebar, `/ampere-wall`) for small wall displays such as the Shelly Wall Display: five pages – Now, Battery, Grid charging, Forecast, Control – each filling exactly one screen, with large figures and large buttons, no scrolling. A bar at the bottom switches between the pages.
- **New card `custom:ampere-wall-card`** (option `page`). Sizes follow the smaller side of the screen, so the text stays readable on any display. Redraws only when a shown value changes (light on slow displays). Tapping a value opens its details; the Control page switches grid charging, solar shift, backup mode and the automatic reserve.
- The integration creates and updates the wall dashboard like the PV dashboard; the action `ampere_modbus.rebuild_dashboard` sets both back. Layout also in `dashboards/wanddisplay.yaml`.
- Tests: solar parser tests no longer depend on the current date.

## 3.2.4 – clearer source status in the solar card

- **Solcast waits for daylight:** Solcast is only asked in daylight and within its daily quota. Before its first answer (for example right after a setup in the evening) or when today's quota is used up, the card now shows a grey light "waiting for daylight" instead of red "not reachable".
- **Errors survive a restart:** the last error of each source (for example `HTTP 400`) is stored, so the card still shows why a source failed after Home Assistant was restarted.

## 3.2.3 – new project name and GitHub address

- New name **SAJ H2 Storage HEMS**. The repository is now `github.com/copperowl-at-dusk/SAJH2StorageHEMS`; GitHub forwards the old addresses. Documentation and issue links in Home Assistant, the code owner, README, user guide, help pages, license notices and comments use the new name and address.
- The integration domain `ampere_modbus` stays the same, so existing installations, entities and dashboards keep working.
- Sun-position tests use a neutral reference location.

## 3.2.2 – links to the GitHub account

- Documentation and issue links pointed to a repository address that no longer existed. Fixed.

## 3.2.1 – state-of-charge forecast over the next day, PV reserve band

- **Forecast horizon:** the state-of-charge forecast of predictive charging now looks at least 36 h ahead, also before the prices of the next day are known (Tibber publishes them around 13:00). Before, it ended with the last known price, so the PV of the next day was missing. Grid charging is still planned only in intervals with a known price. The automatic target uses the same horizon.
- **Chart:** the state-of-charge forecast has its own time axis (6-hour ticks, day names), so it is no longer cut at the end of the price chart.
- **PV reserve band:** with the automatic target on, the area between the automatic target and the battery maximum (charge limit 0x3646, else 100 %) is shaded beige, legend "reserved for PV storage".
- Test: forecast reaches the next day and rises with PV.

## 3.2.0 – status for every limit, backup mode switch, automatic target state of charge

- **Inverter feedback (grid-charge card):** every SOC limit now has a status icon. Limits that are only read show a green ✓ with the read time when they are fresh and fit the other limits; a yellow ⚠ when they were read more than 15 min ago, when the off-grid limit is above the on-grid discharge limit, or when the charge limit is below the target state of charge (the reason is shown below the table and read out by screen readers); a red ✗ when they cannot be read.
- **Backup mode on/off:** new switch *Backup mode* and number *Backup mode reserve* (0x3651), also in the card. On: writes the reserve and sets app mode 2 (Backup); off: back to the app mode before. While a grid-charging window runs (time mode), only the mode it restores afterwards is changed. Events in the activity log.
- **Automatic target state of charge:** new switch *Grid charging target automatic* (needs predictive charging). The set target becomes the maximum; each planning run searches the lowest target (5 % steps, above the current state of charge) that covers the forecast of consumption and PV as well as the maximum would. Shown in the card ("now 55 % from the forecast").
- The automatic target is visible: activity log entry when it changes by 5 % or more ("55 → 70 % (at most 95 %)"), and in the state-of-charge forecast of the grid-charge card as a dashed line, with the set maximum as a dotted line.
- Planner: `PlanResult.shortfall_after_kwh` (shortfall with the planned charging); `auto_target()` in `gridcharge_plan.py`.
- Tests: auto target (2), feedback rows (3 more); 179 passed.

## 3.1.1 – dashboards keep their scroll position

- All cards keep the view steady when they rebuild after an operation or new data: the scroll position (page and scrolling containers), the card height until the new content has settled (1.5 s) and the focus on the control that had it. Before, a card could shrink for a moment (for example while history loads) and the page jumped up.

## 3.1.0 – browse earlier periods in the overview chart

- Overview card: ◀ / ▶ move the chart by one period (12, 24 or 48 h), a date field jumps to a day (shown as at least 24 h), "Now" returns to the live view. The event list follows the shown period.
- Periods without detailed history (recorder purge, 10 days by default) are drawn from hourly means of the long-term statistics, with a note.
- An earlier period is loaded once; the live view refreshes every 5 minutes as before.
- The same navigation in the battery card (SOH and temperature trend, steps of the trend period, default 30 days) and in the grid-charge card (backup reserve and dark-doldrums history, steps of `history_hours`, default 48 h; earlier periods show measured values only, without forecast).
- Solar card: day-by-day navigation through the last 30 days (the archive of the integration): measured power, the day-ahead meta forecast of that day and the single providers, with the forecast-against-measured comparison. New read-only WebSocket command `ampere_modbus/solar_history` (at most 7 days per request).

## 3.0.0 – first stable release

First stable release. It bundles everything since 2.4.0 (betas 2.4.0b1 … 2.5.0b2) and the changes below:
- whole-system card with sun and moon, dashboard created by the integration, own icon
- SAJ branding, license check and third-party notices
- main sensors written anew from the SAJ protocol, setup only through the wizard
- roadmap with EEBUS interface and the remaining independence step (`dev_strategy.md` 3.8, 3.9)

Update from 2.x: entity IDs and history stay the same.

### Status and time for every limit

- Inverter feedback table (grid-charge card): every SOC limit now shows a status with a time, not only the reserve.
  - A limit written through the integration (entity, service or strategy) and confirmed by read-back shows its target, ✓ and the time of the write; a later change on the inverter shows ✗.
  - A limit that was only read shows "read" with the time of the last read.
- The "reserve confirmed" sensor still looks at the reserve (0x3644) only.

## 2.5.0b2 – setup only through the wizard
- **Setup only through the wizard.** The YAML configuration is removed: it was validated but never set anything up, so a YAML entry did nothing. A leftover entry in `configuration.yaml` now shows a repair issue with a link to the setup wizard. Existing installations are not affected.
- New host check in the setup wizard after RFC 1123: IP address or host name, at most 253 characters, a trailing dot is allowed. A dotted number that is not a valid IP address (typo such as 192.168.1.256) is now refused.
- Classes renamed (`SajModbusHub`, `SajConfigFlow`, `SajOptionsFlow`, `MainSensor`, `OperatingModeSensor`); Home Assistant stores no class names, nothing changes for installations.
- The remaining overlap with the original code is now about 45 short lines: imports and Home Assistant patterns, plus the basic structure of the connection handling in `hub.py` (closing and reconnecting).

## 2.5.0b1 – main sensors written anew from the SAJ protocol
- New `core_values.py`: one table of the main values (device information, status, battery, PV strings, flows, energy counters, BMS summary) with their registers, types, scales and rounding, and one converter for all of them. It replaces the hand-written read functions in `hub.py`, which came from the original integration by dboeni. A test keeps the table in line with `registers.py`.
- `sensor.py` and `binary_sensor.py` describe the main sensors in a compact table instead of 70 single blocks; the old text tables in `const.py` are gone.
- Unchanged: all entity IDs, names, units, device and state classes, all numeric values and their types, the device status texts, the read blocks (same start addresses and lengths as before, coexistence with other Modbus clients) and their order. Checked in Home Assistant 2026.2 with randomized register values (366 entities identical) and with an update from 2.4.0b5 on the same configuration (468 entities, history continues).
- Changed texts (display only; nothing in the integration compares them, but check your own automations if they compare these states):
  - Flow texts follow the protocol wording: "PV energy flow" / "PV no output", "No battery energy flow", "No grid energy flow" ("Battery charge", "Grid input" etc. stay).
  - The device error lists the fault code names of the SAJ protocol, section 4.6 (e.g. "TVoltHighFault", "Master Relay Error"), master-2 faults in ascending bit order. Bit 16 of the display word is named "TVoltLowFault" (the protocol writes "SVoltLowFault" twice).
- Device information: the manufacturer is now "SAJ".
- The remaining overlap with the original code is about 60 short lines: imports and Home Assistant patterns, plus the basic structure of the connection handling in `hub.py` (closing and reconnecting), the YAML schema and the host check of the setup dialog. The dboeni notice stays in `LICENSE` and `THIRD_PARTY_NOTICES.md` for earlier versions and as credit.

## 2.4.0b5 – aligned with the SAJ hardware
- New name with SAJ branding (Home Assistant, Marketplace, docs). GitHub forwards the old repository address.
- Descriptions name the actual hardware first: SAJ H2 hybrid inverters with the SAJ B2 battery and the HS2 all-in-one system; it also works with the Ampere.StoragePro (Ampere Storage Pro) in the version with an SAJ inverter, sold by Energiekonzepte Deutschland (EKD), which ceased business after insolvency proceedings were opened on 1 December 2026. New compatibility note: the older Ampere.Storage (SolarMax) is not supported; the newer Ampere.StoragePro E3 does not match H2/B2 in its datasheet values, so check its type plate.
- `THIRD_PARTY_NOTICES.md`: SAJ (Guangzhou Sanjing Electric Co., Ltd.), Energiekonzepte Deutschland GmbH and AMPERE German Electric Innovation GmbH named, with the disclaimer that this project is not affiliated with them.
- Default device name for new set-ups is now "SAJ H2" (was "Ampere.StoragePro"). Existing installations keep their device and entity names.
- Unchanged on purpose, so existing installations and dashboards keep working: the domain `ampere_modbus`, entity IDs and the card types `custom:ampere-…-card`.

## 2.4.0b4 – own icon and complete data credits
- Own integration icon: `brand/` folder with an own drawing (house with PV roof and battery, light and dark, 256 and 512 px). From Home Assistant 2026.3 it is shown instead of the icon the brands directory holds for the domain `ampere_modbus` (that one belongs to the original integration by dboeni). SVG sources in `tools/brand/`.
- Solar card: besides Open-Meteo, the credit line now also names EUMETSAT (satellite radiation), Forecast.Solar and Solcast with the links their terms ask for, each only while the source is in use.
- `THIRD_PARTY_NOTICES.md`: EUMETSAT, the Forecast.Solar link rule and the icon added.
- No change to control, entities or settings.

## 2.4.0b3 – licence notices
- `LICENSE`: the copyright line of dboeni, whose project this integration started from, is back next to the current one.
- New `THIRD_PARTY_NOTICES.md`: notices for dboeni, stanus74 (Holger Freier) and SunCalc (Volodymyr Agafonkin), and the data sources. Both files are now also part of the installed integration.
- Solar card: credit line with links to Open-Meteo and CC BY 4.0 while its data is used.
- No change to control, entities or settings.

## 2.4.0b2 – documentation, field tests and the whole-system card
- User guide (DE/EN/ZH) and in-app help brought up to date with 2.4.0b1: summary, inputs and outputs, first steps with calendars, reserve filling in the reserve chapter, card colours, troubleshooting for reserve, holding and higher demand, new terms.
- New **Appendix A – field tests**: 25 open tests (FT-01 … FT-25) with goal, preconditions, steps, expected result and where to look; results are reported by test ID.
- README (all languages): summary table updated (seven cards, reserve filling, holding, calendars, solar forecast), link to the field tests. Roadmap status updated.
- Option label *Higher-demand calendar (optional)* (DE: *Kalender Mehrbedarfe (optional)*). Both calendars stay optional: without them, with an emptied field or with a missing calendar entity everything runs as normal (checked in the simulator).
- Diagrams (guide, help, PDF): lines run at right angles in lanes between the boxes and never through a box (checked when building); where two lines cross, the horizontal one jumps over the other with a small arc. The functions talk to the hub over one common bus. Labels updated (calendars, reserve filling, holding).
- New **system picture** (DE/EN/ZH): front view of a house with the PV array and sun on the roof, attic and ground floor, and in the basement the inverter, battery, meter and Home Assistant on a Raspberry Pi, joined by energy lines (solid) and data lines (dashed). It appears in the guide, the READMEs and the help, and Home Assistant serves it at `/ampere_modbus/help/system-house.<lang>.svg`, ready to be the background of a picture-elements card later.
- **Own dashboard "PV system"** in the sidebar (`/ampere-pv`), created by the integration on the first start: five tabs, the whole-system card first, tab names in the language of Home Assistant. It is created only if missing; changes made by hand are kept, and an unchanged dashboard takes over the layout of a new version. New options *Create dashboard automatically* (on) and *Show that dashboard to administrators only* (off); new action `ampere_modbus.rebuild_dashboard` (administrators only). Uses the storage of Home Assistant's own dashboards (no public interface exists); on errors the integration runs on and logs a warning. New field test FT-27.
- New card **`ampere-house-card`** (whole system): the system picture with live values (PV, inverter AC, state of charge and battery power, meter, house load, grid). Energy lines move in the direction of the flow, faster at higher power; idle lines fade, and data lines turn red without connection. Tapping a device opens its details. The card finds its sensors itself and is the first card of the overview tab in `dashboards/pv-anlage.yaml`. New field test FT-26.
- House card details: the battery symbol fills with the state of charge (green, amber below 30 %, red below 15 %); the PV modules light up in proportion to PV power ÷ installed power; status rings on inverter (green on grid, blue island mode, red fault, amber standby) and battery (battery health); the house connection shows grid-connected or island mode, and in island mode the grid line turns grey; the internet line shows whether Tibber prices come in. Sun and moon move across the sky from rising to setting at the Home Assistant location, the moon with its current phase; dusk and night sky with stars. Positions are computed in the card (low-precision formulas, about one degree). New attributes `pv_kwp` on the activity sensor and `price_ok` on the plan sensor.

## 2.4.0b1 – reserve charging, holding, higher-demand calendar
- **Fill the reserve**: when the reserve (on-grid discharge limit 0x3644) is raised above the state of charge, the missing energy is charged from the grid in the cheapest known intervals within *Grid charging reserve reached within* hours (default 12 h, counted from the raise), whatever the price.
  - Optional price cap *Grid charging reserve price cap* (0 = none).
  - The window ends as soon as the reserve is reached; an interval that also pays off for price charges on to the target.
  - New switch *Grid charging fill reserve* (on). Works in modes *Price limit* and *Automatic*; mode *Off* never charges.
  - Once reached, it charges again only when at least 3 % are missing. The reserve found on the first start or after the update does not count as raised. Switching the setting off ends a running reserve window.
- **Hold in cheap hours** (predictive mode, switch *Grid charging hold in cheap hours*, on): in cheap intervals the battery keeps its charge and the house runs on the grid, but only where the forecast shows that the energy then replaces dearer grid power later (minus the minimum spread).
  - Written as charge window 7 at 1 % power, so it ends in the inverter by itself.
  - New plan state *holding*; the card shows holding (teal) and reserve charging (orange).
  - A hold must save at least 5 ct and 1 ct per kWh taken from the grid. Switching holding or predictive charging off ends a running hold.
- A price window now ends at the target in predictive mode too. The planner runs off the event loop.
- **Higher-demand calendar** (new option, e.g. parties and their preparation):
  - An event of at least 2 h marks its day; such days stay out of the normal means and profiles.
  - The extra consumption factor is learned hour by hour against the normal profile (start value 1.3, range 0.8–4), with its own learning progress.
  - The predictive forecast uses the factor during the event times.
- **Absence per moment**: the predictive forecast now applies absence (and higher demand) only to the quarter hours an event covers, no longer to the whole horizon.
- Predictive charging: intervals of a chosen block that do not really charge are no longer counted as charging (they were treated as if the house ran on the grid).
- Roadmap: own price forecast beyond the known prices (+48 h).

## 2.3.0b1 – hardening
Result of two independent hardening tests (operating logic under timing, restarts and errors; security review structured by MITRE ATT&CK for ICS and Enterprise).

**Breaking:** new option *Writes only by administrators* (on by default). Users without admin rights can still see everything but no longer change settings that write to the inverter; automations and scripts started by the system are not affected. The action `ampere_modbus.set_forecast` called by a user needs admin rights as well (a long-lived token of an admin user).

- **Restart and reload are safe**: on Home Assistant stop the brake (0x364D) and the charge window are now really restored (the hub only blocks reads and writes after its own shutdown, not while Home Assistant is stopping). Unload, reload and stop wait for a running grid-charging or solar-shift step before restoring, so original values can no longer be lost. The manual backup reserve is saved immediately and on unload.
- **No write storms after errors**: grid charging, solar shift and the manual reserve wait 5 min after a failed write, doubling up to 2 h; a value that breaks a SOC rule is not retried until a limit or the target changes; a reserve fight with another system backs off from 10 min up to 6 h. A global write budget in the hub (at most 20 writes per register per hour and 150 per day, commands excluded) protects the inverter's memory against loops.
- **Protective SOC rules** are checked against 0x3644–0x3646 read fresh under the write lock (no longer against older poll data, also without *Read all registers*).
- The solar shift no longer overwrites a charge power limit that was changed elsewhere while braking (activity event *Charge power limit changed elsewhere*). Grid charging only compares its own bit of 0x3604 (other charge windows may be changed by the user).
- *Clear fault history* needs expert mode (acknowledging the current fault stays allowed); its button starts disabled. Command presses are never merged.
- Writes record the user in the log.
- **Input validation**: NaN and infinite numbers are refused everywhere (entities, settings, registers). Stored settings are checked against their limits on load. Unit ID 0–247, polling interval 5–300 s.
- **Forecast providers**: answers are limited to 2 MB, parsed off the event loop, no redirects; values are checked for plausibility (finite, 0 … 1500 W/m², period 5–60 min, ±3/4 days, at most 2000 rows); the error statistics ignore non-finite values; error texts are shortened.
- **Modbus**: bytes waiting before a request (a late or unsolicited answer) reset the connection instead of being taken as the answer.
- **Solcast key** is no longer sent back to the browser in the options; empty field = keep, separate *Remove Solcast* checkbox.
- Help pages: the generator escapes link and image attributes, allows only safe targets and checks the result.
- **Restores are never blocked**: writes that hand the inverter back (charge window off, original app mode, original charge power limit on stop, unload or switch-off) are counted but never stopped by the write budget. Switching grid charging to *off* or switching the solar shift off is tried at once, also during an error pause; later attempts follow the backoff. A brake change whose Modbus answer was lost is no longer mistaken for a change by another system.
- Forecast downloads are read in pieces up to the 2 MB limit (large answers from the network were cut before). The Solcast site list in the options is limited the same way.
- The Tibber price call has its own 30 s time limit. Stored unit ID and polling interval (also from YAML) are checked against 0–247 and 5–300 s on start. The write budget also counts failed attempts.
- A failed platform setup also releases the solar forecast, the reserve model and the activity log.
- Cards: an old error no longer hides the live status; a value can be sent again right after an error; the solar shift slider no longer blocks updates when dragged back to its start value.

## 2.2.0b4
- **Fix: manual backup reserve changed twice in quick succession.** A new value set while the previous one was still being written (write, settle, read-back) was dropped; the feedback then reported "changed by another system" and the value was only written again after 10 minutes. Now the newest value is written right after the running write, a new target is never throttled, and "changed by another system" (and its activity event) only appears when the inverter had confirmed exactly this target before. A target that is not written yet shows "checking" or "not written yet".
- **Generalised for every setting that writes to the inverter**: the hub coalesces quick repeated writes of the same register ("latest wins": no value lost, intermediate values skipped, each caller gets the result of the value written after it; an invalid newest value fails only for its caller). `hub.write_pending(key)` tells controllers that a write is running; grid charging no longer reports an override for a register that is being written, the reserve feedback shows "checking". The solar shift runs a tick requested during a running one right afterwards (a changed brake power or limit no longer waits for the next minute). The grid charging and solar shift cards send each slider value only once.

## 2.2.0b3
- **Inverter feedback** in the grid charging card: grid state (on grid / off grid – power cut) from 0x4004, active app mode 0x4022 (hint when it differs from 0x3647), state-of-charge bar with off-grid limit and reserve, energy available in a power cut, and target against actual of 0x3644, 0x3645, 0x3646 and 0x3651 with confirmation time.
- New binary sensor *Backup reserve not confirmed* (problem while the inverter reports another value than the manual reserve) and sensor *Backup energy available* (kWh, recorded).
- Activity log: off-grid started / ended (with duration), backup reserve written – confirmed, backup reserve differs; the overview card shades off-grid operation.

## 2.2.0b2
- **Manual backup reserve**: switch *Backup reserve automatic* and number *Backup reserve manual* (on-grid discharge limit 0x3644, 5–95 %); written with the SOC rules and written again at most every 10 min if changed elsewhere; controls in the grid charging card.
- **Learning progress** in the cards (balance, grid charging, solar shift, solar forecast): one bar per learner with % and amount (days, values, sun positions) – day type 7 days, consumption profile 14, PV profile 7, daily load 14, release offset 14, error statistics 300 values per source, peak power 200 values, shading map by sun positions of the year, drift 365 days. Attribute `learning` on the sensors.
- **User guide** in German, English and Chinese (`docs/guide/`): block diagram, architecture with inputs and outputs, concept and rules per function, every setting with its effect and expected behaviour, learning progress, troubleshooting. Served by the integration under `/ampere_modbus/help/` and opened by the new **?** button in every card; `tools/build_docs.py` builds diagrams and help pages.
- Dashboard file: new 4th tab *Solarprognose* with the solar card (48 h history).
- Chinese and Japanese name of *Solar forecast 24 h* no longer equals *PV forecast 24 h* (自有光伏预测 24 小时 / 独自の太陽光予測 24 時間).

## 2.2.0b1
- **Own solar forecast (optional)**, 48 h in 15-minute steps: own requests to Open-Meteo (DWD ICON, irradiance on the module plane), Forecast.Solar public and Solcast hobbyist (optional key), plus Open-Meteo satellite irradiance as measured reference. Guided setup in the options menu (*Connection, plant and grid charging* · *Solar forecast* · *Add Solcast*): the forecast works after the first source; Solcast can be added later – the API key is checked right away and the rooftop is chosen from the account's list. Optionally enters the forecast in the field *PV forecast sensor*.
- **Forecast against measurement** in the solar card: the day-ahead meta forecast for the past hours as a dashed line over the measured PV, with the deviation of the shown period.
- **Status light per source**: green up to date, yellow not up to date (still used), red not reachable (not used), grey off; only green and yellow sources enter the meta forecast and the weights.
- Archive by lead time (0–6, 6–24, 24–48 h); error statistics per source relative to the clear-sky energy (half-life 21 days); meta forecast with learned correction factors and inverse-variance weights, band P10 … P90.
- Plant model: Kalman filter for the effective peak power and its drift (measured PV against satellite irradiance), shading map by sun position, snow/outage rejection; own sun position, clear-sky and PV model (no libraries).
- Hand-over: P50 to the forecast interface (`pv_kw`), cautious P25 for predictive grid charging.
- New card `ampere-solar-card`; sensors *Solar forecast 24 h* and *Effective peak power*.

## 2.1.0b2
- **Predictive grid charging (optional)**: new switch *Grid charging predictive* and number *Grid charging consumption margin*. The planner forecasts the state of charge up to the end of the known prices from the learned hourly consumption (14 days at home, absence days separately), PV (forecast or 7-day mean) and the on-grid discharge limit. Cheap neighbouring intervals are valued as a block in money (avoided grid energy at the later prices − cost − minimum spread per kWh bought). Without a profile, target charging applies.
- **Per-interval thresholds** in the grid charging card: stepped "pays off up to" line, intervals below their own threshold marked, criterion at the cheapest coming interval; forecast state of charge with and without the plan.
- Daily balance stores the hourly consumption profile (survives restarts; re-learn clears it).
- New plan state *Battery lasts* (`enough`).
- Hysteresis: a running charge window whose end moves by up to 15 minutes is not rewritten.

## 2.1.0b1
- **New card `ampere-overview-card`**: what the battery does now and why; chart of PV, house, battery and grid power with the state of charge over 12/24/48 h; grid charge windows and solar brake phases shaded; totals for the period (charged, of which from the grid, discharged, import, export, PV); event list with reasons.
- **Activity log**: grid charging and solar shifting record every decision with its reason (start, change, end, override by another system, daily decision, brake, release, learning, reset, problems, restarts). Kept for 7 days and across restarts. New sensor *Activity log*.
- **Signed flow sensors** for the chart: PV, battery (+ charge / − discharge), grid (+ import / − export), house consumption.
- Dashboard file with a new first tab *Übersicht*.

## 2.0.0
First stable release of the 1.9 beta line. It is the basis for replacing an existing HEMS; until that is done, the integration still runs alongside the KiwiGrid/EKD HEMS.

- **Grid charging by price** (Tibber): plan only, price limit or automatic; efficiency check, own charge slot, original settings restored.
- **Learned daily balance**: night need, solar surplus, day type and absences come from long-term statistics. What has been learned survives restarts, and can be re-learned by hand or repairs itself.
- **Self-adapting solar charge shifting** to the midday peak, with a feed-in limit and a learned offset.
- **Forecast interface** `set_forecast` (PV, dark-doldrums probability) and a backup-reserve preview.
- **Battery health, inverter clock and full register access** with safety tiers and SOC protection rules.
- **Multilingual**: UI in English, German, Simplified Chinese and Japanese; documentation in English, German and Simplified Chinese with screenshots per language.
- **Cards** follow the Apple Human Interface Guidelines and WCAG AA.
- **Migration from 1.x**: entity IDs and recorder history are kept. A repair issue points to dashboards or automations that still use the old mode texts.
- **Documentation**: English code comments throughout; `dev_strategy.md` with the principles and the roadmap.
- **Breaking change from 1.8 and earlier**: mode select options are now `off` / `limit` / `auto`.

## 1.9.0b8
- Daily balance card: the statistics source line ("Long-term statistics (hourly)") follows the viewer's language instead of the server language.
- README screenshots per language: English, German and Simplified Chinese versions of all card images.

## 1.9.0b7
- Version number in the integration matches the release tag again (1.9.0b6a was published with manifest 1.9.0b6).
- Documentation: English code comments and docstrings throughout, README in English, German and Simplified Chinese, network-security notes, this changelog. No functional changes compared with 1.9.0b6.

## 1.9.0b6
- The learned daily balance is stored and restored on start; the solar shift no longer starts without its PV window after a restart.
- **Re-learn by hand:** buttons *Re-learn daily balance* and *Reset solar shift learning*, also in both cards with a confirmation step.
- **Automatic self-repair:** broken or implausible stored learning data is reset on start and evaluated again; failed or empty evaluations are retried after 5 minutes.

## 1.9.0b5
- Repair issue (Settings → Repairs) when YAML files or dashboards still use the old mode texts "Aus", "Preisgrenze" or "Automatisch" together with the mode selects. Nothing is changed automatically.
- Card colours of the accessibility layer only apply in browsers that support `color-mix()`; older app WebViews keep the previous colours.
- The migration check fails on unexpected entity id, unit, state class or state changes.
- Traditional Chinese systems get the Simplified Chinese texts, also for entity names.
- Translated attribute copies are no longer written to the recorder.

## 1.9.0b4
- **Languages:** German, English, Simplified Chinese and Japanese; every other language falls back to English. Covers setup and options dialogs, entity names and states, the `set_forecast` action, runtime messages and all cards.
- Backend texts and error messages are shown in each viewer's profile language (not only the system language).
- **Accessibility** of the cards following Apple's Human Interface Guidelines and WCAG AA: contrast ≥ 4.5:1, text ≥ 11 px, touch targets ≥ 44 px, screen-reader labels, visible focus, reduced motion.
- Fix: grid charging kept its stop listener after unloading the integration.
- **Breaking:** the mode selects of grid charging and solar shift use the values `off`, `limit`, `auto` instead of German labels.
- The attribute `need_source` of the backup reserve sensor reports `night` or `daily`.

## 1.9.0b3
- Solar charge shifting (part 2b): on surplus days the battery charges slowly in the morning and takes the midday peak; learned release offset.
- Dashboard file `dashboards/pv-anlage.yaml` with three tabs (settings, solar shift, maintenance); screenshots in `docs/images`.

## 1.9.0b2 / 1.9.0b1
- Daily balance learning model (part 2a) from the long-term statistics: night need, solar surplus, day type, "battery full" time.
- Absence calendar option: away days are learned separately.

## 1.8.x
- Grid charging by Tibber price (modes off / price limit / automatic), planning only by default, charge slot 7 on the inverter when control is on.
- Forecast input for an outer control loop (`ampere_modbus.set_forecast`): PV forecast and dark-doldrums probability.
- Backup reserve sensor with preview for dark doldrums.
- Inverter clock card with sync and read buttons; precise sync (time taken right before sending).
- Cards registered as dashboard resources (needed since Home Assistant 2026.8).

## 1.7.x
- Own Modbus TCP client (no pymodbus, no third-party libraries).
- Complete SAJ H2 register map as data (`registers.py`), number/select/time/button entities, writing off by default, expert mode.
- Battery health card.

## 1.6
- BMS battery stack readout (0xA000…), smaller realtime read blocks, removal of stale devices.

## 1.3
- Hardened Modbus communication (smaller chunks, pacing, one transaction at a time, reconnect after errors), partial update tolerance, stable unique ids by config entry id.

## 1.2
- Grid import/export energy counters, AC grid voltage and frequency with plausibility filter, island/grid mode binary sensors, KiwiGrid coexistence.
