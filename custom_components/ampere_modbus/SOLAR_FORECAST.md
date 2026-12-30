# Own solar forecast – method

Technical description of the self-adapting solar forecast of MAG SAJ H2 Storage Connect.
Code: `solar_ha.py` (fetch, archive, schedule, hand-over), `solar_learn.py` (statistics, plant filter,
shading, meta forecast), `solar_geo.py` (sun position, clear sky, PV model), `solar_sources.py` (provider requests).
User view: user guide, section 4.5 (DE/EN/ZH).

## 1. Result

Every 5 minutes the integration rebuilds a PV forecast for the next 48 h in 15-minute steps, as a band
P10 · P25 · P50 · P75 · P90. It combines up to three providers, weighted by how accurate each one was
against the PV energy measured by the inverter. P50 goes to the forecast interface (`pv_kw`) after new
data, at least every 15 minutes; P25 goes to predictive grid charging. Nothing in the solar forecast writes to the inverter.

![Signal flow](../../docs/images/diagram-solar.en.svg)

## 2. Principle: two errors, learned separately

| Error | Compared | Learns | Used for |
|---|---|---|---|
| Weather error of each source | forecast of the source ↔ measured PV energy | factor *a* and error variance σ² per source and lead class | weights of the meta forecast |
| Plant error | measured PV ↔ satellite irradiance through the plant model | effective peak power *k*, drift *d*, shading map | conversion of irradiance into power |

Keeping them apart means a shaded module or snow does not make a weather provider look bad, and a bad
weather forecast does not change the plant model.

All errors are divided by the clear-sky energy `cs` of the quarter hour (`solar_geo.clear_sky_energy`), so a
winter quarter hour weighs as much as a summer one.

## 3. Sources and archive

| Source | Delivers | Request interval | Notes |
|---|---|---|---|
| Open-Meteo (DWD ICON) | plane irradiance (W/m²), air temperature, wind | 30 min | converted with the plant model |
| Forecast.Solar public | PV power | 60 min | today and tomorrow |
| Solcast hobbyist (optional) | PV power | 105 min, at most 8 per day | API key and site |
| Open-Meteo satellite | measured irradiance | 30 min | reference for the plant model, not a forecast |

For each quarter hour and each of the three lead classes `LEADS` = 0–6 h, 6–24 h, 24–48 h, the forecast whose
lead time is nearest the middle of the class (3 h, 15 h, 36 h) is archived with its lead time
(`archive[source][class][key] = [value, lead_h]`); night quarters are skipped. The archive and the measurements are kept for
`KEEP_DAYS` = 30 days. Status light per source: green = up to date, yellow = older but still used (up to
24 h, and a forecast source only while its last forecast still reaches at least 6 h ahead), red = not reachable (not used), grey = off.

## 4. Weather error per source (`Stat`)

After a quarter hour with measured energy `y` (kWh), each archived forecast `f` of that quarter updates the
statistic of its source and lead class (`Stat.update`), skipped below a sun elevation of `MIN_ELEV` = 5° or a
clear-sky energy below `MIN_CS_KWH` = 0.02 kWh.

Normalised values: `fn = f / cs`, `yn = y / cs`.

- **Forgetting:** all sums are multiplied by `0.5 ^ (Δt / 21 days)` before each update (`HALF_LIFE_DAYS` = 21),
  by clock time, so nights do not stop it.
- **Bias factor** (least squares through the origin with a prior of `PRIOR_N` = 20 samples at factor 1 and a typical `fn²` of 0.1):

  `a = (Σ w·fn·yn + 2) / (Σ w·fn² + 2)`, limited to 0.5 … 1.6

- **Error variance** of the corrected error `e = a·fn − yn`, with the prior variance `PRIOR_VAR` = 0.04 (σ = 20 % of clear sky):

  `σ² = (Σ w·e² + 20 · 0.04) / (Σ w + 20)`

A new source therefore starts with `a` ≈ 1 and σ ≈ 20 %; measurements move it away from there.

## 5. Meta forecast (`combine`)

For each future quarter hour, each available source forecast `f_i` is taken with the statistic of its lead class:

- weight `w_i = 1 / max(σ_i², 1e-4)`
- `P50 = Σ w_i · a_i · f_i / Σ w_i`

Band:

- `var = σ²_meta` of the same lead class once the meta forecast has at least 50 evaluated quarter hours in that
  lead class (`n`, counted ever, not decayed), else `σ²` of the best
  (smallest-variance) source; the sources share weather models, so their errors are correlated and averaging
  hardly reduces them
- `σ = sqrt(max(var, 0.5 · σ²_best)) · cs`
- `P = clamp(P50 + z · σ, 0, max(1.3 · cs, P50))` – P50 itself is not capped, only the band above it – with z = −1.2816 (P10), −0.6745 (P25), 0, +0.6745 (P75), +1.2816 (P90)

Note on `cs`: learning (sections 4 and 5, statistics) divides by the clear-sky energy at the **nominal** peak
power; when the meta forecast is built, `cs` (which scales σ and the 1.3 cap) is computed with the **learned**
peak power *k*. Both are clear-sky energies of the same quarter hour; they differ by the factor k / nominal.

### Worked example (made-up numbers, cs = 1 kWh per quarter hour = 4 kW)

| | Forecast.Solar | Open-Meteo |
|---|---|---|
| raw forecast | 2.0 kW | 2.4 kW |
| factor *a* | 0.90 | 1.05 |
| corrected | 1.80 kW | 2.52 kW |
| σ (share of clear sky) | 15 % | 20 % |
| weight 1/σ² | 44.4 | 25.0 |
| share | 64 % | 36 % |

`P50 = (44.4 · 1.80 + 25.0 · 2.52) / 69.4 ≈ 2.06 kW`; band from the best source: σ = 0.15 · 4 kW = 0.6 kW,
so P10 ≈ 2.06 − 1.2816 · 0.6 ≈ 1.29 kW and P90 ≈ 2.83 kW.

The meta forecast is evaluated like a source (`stats["meta"]`); the live chart and the history compare its
day-ahead value (6–24 h lead, else 0–6 h) with the measurement.

## 6. Plant model

### PV model (`model_energy_per_kwp`, `solar_geo.pv_energy`)

`P = k · POA / 1000 · (1 + γ · (T_cell − 25 °C)) · shading(az, elev)` with γ = −0.35 %/K and the cell
temperature after Faiman (U0 = 25 W/(m²K), U1 = 6.84 W s/(m³K); 10 °C and 1 m/s if unknown).

### Kalman filter (`PlantFilter`)

State: effective peak power `k` (kWp; module power × system losses × satellite deviation, not the module
nameplate) and drift `d` (kWp per day). Measurement model `y = k · h`, `h` = model energy per kWp from the
satellite irradiance (temperature and shading included). Quarter hours are used `PLANT_DELAY` = 3 h late,
when the satellite value is there, and only with satellite irradiance ≥ 150 W/m² and sun elevation ≥ 5°.

- Prediction per day `dt`: `k += d·dt`; process noise `Q_K` = 4e-6 kWp²/day, `Q_D` = 1e-11/day.
- Measurement noise: `r = 4 · ((0.08 · k·h)² + 0.005²)` – satellite about 8 % per quarter hour, variance ×4
  because its errors are correlated over hours and days.
- Rejected (snow, outage, curtailment): `y < 0.3·k·h`, `y > 1.8·k·h`, or after 20 samples more than 3 σ off.
- Drift is reported (% per year) only after one year of data, because the seasons dominate before.

### Shading map (`Shading`)

Cells of 10° azimuth × 5° elevation collect the ratio `measured / (k · model without shading)`, only from
clear quarter hours that the filter accepted (satellite irradiance ≥ 60 % of clear sky), as a slow mean over at most 200 samples.
A cell acts from 5 samples on, limited to 0.2 … 1.1.

## 7. Hand-over

- P50 → forecast interface `pv_kw` (15-minute series). An external `set_forecast` from the last 6 h is not
  overwritten.
- P25 → predictive grid charging (cautious value).
- History for the solar card: WebSocket command `ampere_modbus/solar_history` (read only, at most 7 days per
  request) returns measured power, the archived day-ahead meta forecast and the sources for an earlier period
  within the archive.

## 8. Planned

- Residual analysis with hints on systematic errors.
- Neural correction after about 60 days of data, with its own learning progress.
