"""Own solar forecast in Home Assistant: fetch, archive, learn, combine and hand over.

Data flow (konzept/solarprognose):

    Open-Meteo ICON (irradiance) ─┐
    Solcast (PV, optional) ───────┼─► archive by lead class ─► error statistics per source ─┐
    Forecast.Solar (PV) ──────────┘                                                         ▼
    Open-Meteo satellite ─► measured irradiance ─► Kalman filter (kWp, drift), shading ─► meta forecast
    PV power of the inverter ─► measured energy per quarter hour ──────────────────────┘   (P10…P90)
                                                                                             │
                                                    forecast interface (pv_kw) ◄─────────────┘

All requests are own code on Home Assistant's HTTP session; no third-party
integration is needed.  The coordinates leave Home Assistant only towards the
three providers.  Nothing here writes to the inverter.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfEnergy
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import solar_geo as geo
from . import solar_residual as res
from . import solar_sources as src
from .const import (
    CONF_PV_AZIMUTH,
    CONF_PV_NOMINAL_POWER_KW,
    CONF_PV_TILT,
    CONF_SOLCAST_API_KEY,
    CONF_PV_FORECAST_ENTITY,
    CONF_PV_LINK_PENDING,
    CONF_SOLAR_NN,
    CONF_SOLCAST_SITE,
    CONF_USE_FORECAST_SOLAR,
    CONF_USE_OPEN_METEO,
    DEFAULT_PV_AZIMUTH,
    DEFAULT_PV_NOMINAL_POWER_KW,
    DEFAULT_PV_TILT,
    DOMAIN,
)
from .forecast import Series
from .solar_learn import (
    KEEP_DAYS,
    LEADS,
    MIN_CS_KWH,
    MIN_ELEV,
    Plant,
    PlantFilter,
    Shading,
    Stat,
    combine,
    from_key,
    key,
    lead_class,
    model_energy_per_kwp,
)

_LOGGER = logging.getLogger(__name__)

QUARTER = timedelta(minutes=15)
HORIZON_H = 48
TIMEOUT = 25                         # seconds per request
# Minimum time between requests per source (Solcast: 10 per UTC day, 8 used in daylight).
EVERY = {"open_meteo": timedelta(minutes=30), "forecast_solar": timedelta(minutes=60),
         "solcast": timedelta(minutes=105), "satellite": timedelta(minutes=30)}
MAX_BODY = 2_000_000          # bytes per answer of a forecast provider
SOLCAST_PER_DAY = 8
# Status per source: green = up to date, yellow = not up to date (still used), red = not reachable
# (not used). "Up to date" = last success within this age (Solcast pauses at night).
GREEN_AGE = {"open_meteo": timedelta(minutes=90), "forecast_solar": timedelta(hours=2, minutes=30),
             "solcast": timedelta(hours=4), "satellite": timedelta(hours=2)}
YELLOW_AGE = timedelta(hours=24)
NIGHT_GREEN_AGE = timedelta(hours=18)        # Solcast and satellite at night
STORE_VERSION = 1
PLANT_DELAY = timedelta(hours=3)     # the satellite value of a quarter arrives 20 min … 2 h late
SAVE_DELAY = 900                     # seconds; the store is about 1 MB, written at most every 15 min


class SolarForecast:
    """Fetches the sources, learns their errors and the plant, publishes the meta forecast."""

    def __init__(self, hass, entry, hub, forecast_input=None) -> None:
        """Read the plant from the options; ``async_setup`` loads the store and starts the timers."""
        self.hass, self.entry, self.hub, self.forecast_input = hass, entry, hub, forecast_input
        data = {**entry.data, **entry.options}
        self.plant = Plant(
            lat=float(hass.config.latitude), lon=float(hass.config.longitude),
            tilt=float(data.get(CONF_PV_TILT, DEFAULT_PV_TILT)),
            azimuth=float(data.get(CONF_PV_AZIMUTH, DEFAULT_PV_AZIMUTH)),
            kwp_nominal=float(data.get(CONF_PV_NOMINAL_POWER_KW, DEFAULT_PV_NOMINAL_POWER_KW)),
        )
        self.solcast_key = (data.get(CONF_SOLCAST_API_KEY) or "").strip() or None
        self.solcast_site = (data.get(CONF_SOLCAST_SITE) or "").strip() or None
        self.use = {"open_meteo": bool(data.get(CONF_USE_OPEN_METEO, True)),
                    "forecast_solar": bool(data.get(CONF_USE_FORECAST_SOLAR, True)),
                    "solcast": bool(self.solcast_key and self.solcast_site),
                    "satellite": True}
        self.ok_at: dict[str, Optional[datetime]] = {s: None for s in (*src.SOURCES, "satellite")}
        self.sun_cells: set[str] = set()   # shading cells the sun passes in a year (for the progress)
        self._store = Store(hass, STORE_VERSION, f"{DOMAIN}.solar.{entry.entry_id}")
        # Archive: source → lead class → key → value (open_meteo: [poa, temp, wind]; others: kWh).
        # Each entry is [value, lead hours]; per class the forecast nearest to the class middle is kept.
        # "meta" is the forecast as served (with the correction); "meta_raw" without it (for the residuals).
        self.archive: dict[str, list[dict[int, Any]]] = {s: [{}, {}, {}] for s in (*src.SOURCES, "meta", "meta_raw")}
        self.latest: dict[str, dict[int, Any]] = {s: {} for s in src.SOURCES}
        self.measured: dict[int, float] = {}          # key → kWh (closed quarters)
        self.satellite: dict[int, float] = {}         # key → W/m²
        self.stats: dict[str, list[Stat]] = {s: [Stat(), Stat(), Stat()] for s in (*src.SOURCES, "meta")}
        self.filter = PlantFilter(k=self.plant.kwp_nominal)
        self.shading = Shading()
        # R06: residual analysis and neural correction (switch in the options).
        self.residuals = res.Residuals()
        self.correction = res.Correction()
        self.nn_enabled = bool(data.get(CONF_SOLAR_NN, True))
        self.nn_active = False
        self.last_eval: Optional[int] = None
        self.last_plant_eval: Optional[int] = None
        self.fetched: dict[str, Optional[datetime]] = {s: None for s in (*src.SOURCES, "satellite")}
        self.errors: dict[str, Optional[str]] = {s: None for s in (*src.SOURCES, "satellite")}
        self.solcast_calls: dict[str, int] = {}       # UTC date → requests
        self.meta: dict[int, dict[str, float]] = {}   # key → p10…p90 (kWh)
        self._acc: dict[int, list[float]] = {}        # key → [Wh·s, seconds] (open quarter)
        self._last_sample: Optional[datetime] = None
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []
        self._busy = False
        self._published: Optional[datetime] = None

    # ------------------------------------------------------------------ lifecycle
    async def async_setup(self) -> None:
        """Load the store, listen to the inverter and start the 15-minute cycle."""
        await self._async_load()
        self._unsubs.append(self.hub.async_add_listener(self._on_hub))
        self._unsubs.append(async_track_time_interval(self.hass, self._async_cycle, timedelta(minutes=5)))
        self.hass.async_create_task(self._async_cycle())
        self.hass.async_create_task(self._async_sun_cells())

    async def _async_sun_cells(self) -> None:
        """Shading cells the sun reaches in a year at this place (hourly, once, off the event loop)."""
        from .learning import sun_cells_year

        try:
            p = self.plant
            self.sun_cells = await self.hass.async_add_executor_job(
                sun_cells_year, p.lat, p.lon, geo.sun_position, Shading.cell, MIN_ELEV)
        except Exception:  # noqa: BLE001 - display only
            _LOGGER.debug("Sun cells not computed", exc_info=True)

    async def async_unload(self) -> None:
        """Stop timers and listeners and save the store now (a reload reads it at once)."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        try:
            await self._store.async_save(self._to_store())
        except Exception:  # noqa: BLE001 - saving is best effort
            _LOGGER.debug("Solar forecast store not saved on unload", exc_info=True)

    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        """Call ``cb`` after each cycle; returns the function that removes it."""
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        """Tell the entities to write their state."""
        for cb in list(self._listeners):
            cb()

    # ------------------------------------------------------------------ measurement
    def _on_hub(self) -> None:
        """Integrate the PV power of each inverter poll into the running quarter hour."""
        now = dt_util.utcnow()
        power = (self.hub.data or {}).get("totalpvpower")
        last, self._last_sample = self._last_sample, now
        if not isinstance(power, (int, float)) or last is None:
            return
        dt = (now - last).total_seconds()
        if dt <= 0 or dt > 180:          # gap (restart, connection loss): do not bridge it
            return
        # Split the sample at the quarter boundary.
        t = last
        while t < now:
            q = geo.floor_quarter(t)
            end = min(now, q + QUARTER)
            secs = (end - t).total_seconds()
            acc = self._acc.setdefault(key(q), [0.0, 0.0])
            acc[0] += max(0.0, float(power)) * secs
            acc[1] += secs
            t = end

    def _close_quarters(self, now: datetime) -> None:
        """Move finished quarter hours into ``measured`` (only if mostly covered)."""
        current = key(geo.floor_quarter(now))
        for k in [k for k in self._acc if k < current]:
            ws, secs = self._acc.pop(k)
            if secs >= 0.8 * QUARTER.total_seconds():
                # Mean power × 0.25 h, scaled to the full quarter.
                self.measured[k] = ws / secs * 0.25 / 1000.0

    # ------------------------------------------------------------------ cycle
    async def _async_cycle(self, *_: Any) -> None:
        """Fetch due sources, learn from finished quarters, rebuild the meta forecast."""
        if self._busy:
            return
        self._busy = True
        try:
            now = dt_util.utcnow()
            self._close_quarters(now)
            fetched = await self._async_fetch_due(now)
            self._evaluate(now)
            self._build_meta(now)
            # Hand over after new data, else every 15 minutes (the interface stores each update).
            if fetched or self._published is None or now - self._published >= QUARTER:
                self._publish(now)
                self._published = now
            self._prune(now)
            self._store.async_delay_save(self._to_store, SAVE_DELAY)
        except Exception:  # the forecast must never break the integration
            _LOGGER.exception("Solar forecast cycle failed")
        finally:
            self._busy = False
            self._notify()

    async def _get_json(self, url: str, headers: Optional[dict[str, str]] = None) -> Any:
        """GET a JSON document; raises on HTTP or network errors."""
        session = async_get_clientsession(self.hass)
        async with asyncio.timeout(TIMEOUT):
            # No redirects (the APIs need none), at most MAX_BODY bytes, parsed off the event loop.
            async with session.get(url, headers=headers or {}, allow_redirects=False) as resp:
                if resp.status == 429:
                    raise src.SourceError("rate limit (HTTP 429)")
                if resp.status >= 300:
                    raise src.SourceError(f"HTTP {resp.status}")
                if (resp.content_length or 0) > MAX_BODY:
                    raise src.SourceError("answer too large")
                # Read the whole body in pieces; one read() only returns what is buffered.
                parts: list[bytes] = []
                size = 0
                async for chunk in resp.content.iter_chunked(65536):
                    size += len(chunk)
                    if size > MAX_BODY:
                        raise src.SourceError("answer too large")
                    parts.append(chunk)
                body = b"".join(parts)
        try:
            return await self.hass.async_add_executor_job(json.loads, body)
        except ValueError as err:
            raise src.SourceError("invalid JSON") from err

    def _due(self, name: str, now: datetime) -> bool:
        """True if the source has not been asked for its interval."""
        last = self.fetched.get(name)
        return last is None or now - last >= EVERY[name]

    async def _async_fetch_due(self, now: datetime) -> bool:
        """Ask every source that is due; one failing source does not stop the others.

        Returns:
            True if at least one source delivered new data.
        """
        got = False
        p = self.plant
        jobs = []
        if self.use["open_meteo"] and self._due("open_meteo", now):
            jobs.append(("open_meteo", src.open_meteo_url(p.lat, p.lon, p.tilt, p.azimuth, HORIZON_H), None))
        if self.use["forecast_solar"] and self._due("forecast_solar", now):
            jobs.append(("forecast_solar", src.forecast_solar_url(p.lat, p.lon, round(p.tilt), round(p.azimuth), p.kwp_nominal), None))
        if self._due("satellite", now):
            jobs.append(("satellite", src.open_meteo_satellite_url(p.lat, p.lon, p.tilt, p.azimuth, now), None))
        if self.use["solcast"] and self._due("solcast", now) and self._solcast_allowed(now):
            jobs.append(("solcast", src.solcast_url(self.solcast_site, HORIZON_H),
                         {"Authorization": f"Bearer {self.solcast_key}"}))
        for name, url, headers in jobs:
            self.fetched[name] = now
            try:
                data = await self._get_json(url, headers)
                self._ingest(name, data, now)
                self.errors[name] = None
                self.ok_at[name] = now
                got = True
            except (src.SourceError, asyncio.TimeoutError, OSError, ValueError) as err:
                self.errors[name] = (str(err) or type(err).__name__)[:200]
                _LOGGER.debug("Solar source %s failed: %s", name, err)
            except Exception as err:  # aiohttp errors and anything unexpected
                self.errors[name] = type(err).__name__
                _LOGGER.debug("Solar source %s failed", name, exc_info=True)
        return got

    def _solcast_possible(self, now: datetime) -> bool:
        """True if a Solcast request would be allowed now (daylight, quota left); counts nothing."""
        if self.solcast_calls.get(now.date().isoformat(), 0) >= SOLCAST_PER_DAY:
            return False
        elev, _ = geo.sun_position(now, self.plant.lat, self.plant.lon)
        return elev >= -3

    def _solcast_allowed(self, now: datetime) -> bool:
        """Solcast only in daylight and at most SOLCAST_PER_DAY times per UTC day (counts the request)."""
        if not self._solcast_possible(now):
            return False
        day = now.date().isoformat()
        self.solcast_calls = {day: self.solcast_calls.get(day, 0) + 1}
        return True

    def _ingest(self, name: str, data: Any, now: datetime) -> None:
        """Parse a response and file it: latest series plus archive by lead class."""
        if name == "satellite":
            for t, v in src.parse_open_meteo(data).items():
                self.satellite[key(t)] = v["poa"]
            return
        if name == "open_meteo":
            series = {t: [v["poa"], v.get("temp"), v.get("wind")] for t, v in src.parse_open_meteo(data).items()}
        elif name == "forecast_solar":
            series = src.parse_forecast_solar(data)
        else:
            series, _band = src.parse_solcast(data)
        latest: dict[int, Any] = {}
        for t, v in series.items():
            if t + QUARTER <= now:
                continue                 # past quarters are no forecast
            k = key(t)
            latest[k] = v
            self._file(name, t, now, v)
        self.latest[name] = latest

    def _file(self, name: str, t: datetime, now: datetime, value: Any) -> None:
        """Archive a forecast value; per lead class the one nearest the class middle stays.

        Night quarters are not archived (nothing to learn there).
        """
        p = self.plant
        if geo.clear_sky_poa(t + QUARTER / 2, p.lat, p.lon, p.tilt, p.azimuth) <= 0:
            return
        lead = (t - now).total_seconds() / 3600.0
        c = lead_class(lead)
        if c is None:
            return
        middle = sum(LEADS[c]) / 2.0
        old = self.archive[name][c].get(key(t))
        if old is None or abs(lead - middle) < abs(float(old[1]) - middle):
            self.archive[name][c][key(t)] = [value, round(lead, 2)]

    # ------------------------------------------------------------------ learning
    def _energy(self, name: str, value: Any, t: datetime) -> Optional[float]:
        """Forecast energy (kWh) of a source value: irradiance through the plant model."""
        if value is None:
            return None
        if name == "open_meteo":
            poa, temp, wind = value
            return model_energy_per_kwp(self.plant, t, poa, temp, wind, self.shading) * self.filter.k
        return float(value)

    def _evaluate(self, now: datetime) -> None:
        """Learn from every finished, measured quarter hour since the last run."""
        p = self.plant
        for k in sorted(self.measured):
            if self.last_eval is not None and k <= self.last_eval:
                continue
            t = from_key(k)
            y = self.measured[k]
            elev, az = geo.sun_position(t + QUARTER / 2, p.lat, p.lon)
            # Same clear-sky basis as the band of the meta forecast: the learned peak power k.
            cs = geo.clear_sky_energy(t, p.lat, p.lon, p.tilt, p.azimuth, self.filter.k)
            self.last_eval = k
            if elev < MIN_ELEV or cs < MIN_CS_KWH:
                continue
            # Weather error of each source and lead class.
            for name in src.SOURCES:
                for c in range(len(LEADS)):
                    f = self._energy(name, (self.archive[name][c].get(k) or [None])[0], t)
                    if f is not None:
                        self.stats[name][c].update(f, y, cs, k)
            # The meta forecast itself (its errors give the band).
            for c in range(len(LEADS)):
                m = self.archive["meta"][c].get(k)
                if m is not None:
                    self.stats["meta"][c].update(float(m[0]), y, cs, k)
            # Residuals of the day-ahead forecast without correction (else the short-term one).
            raw = self.archive["meta_raw"][1].get(k) or self.archive["meta_raw"][0].get(k)
            if raw is not None:
                self._learn_residual(k, t, float(raw[0]), y, cs, elev, az)
        self._evaluate_plant(now)
        self._update_nn_state()

    def _local(self, t: datetime) -> datetime:
        """Middle of a quarter hour in local time."""
        return (t + QUARTER / 2).astimezone(dt_util.DEFAULT_TIME_ZONE)

    def _nn_input(self, t: datetime, f_cs: float, elev: float, az: float, temp: Optional[float]) -> list[float]:
        loc = self._local(t)
        return res.features(f_cs, elev, az - self.plant.azimuth, loc.timetuple().tm_yday,
                            loc.hour + loc.minute / 60.0, temp)

    def _learn_residual(self, k: int, t: datetime, f: float, y: float, cs: float, elev: float, az: float) -> None:
        """One finished quarter into the residual statistics and the correction network."""
        loc = self._local(t)
        temp = self._om_weather(k)[0]
        self.residuals.update(k, (y - f) / cs, res.bins_of(loc.hour, elev, loc.month, f / cs, temp))
        self.correction.learn(k, self._nn_input(t, f / cs, elev, az, temp), f / cs, y / cs, loc.date().isoformat())

    def _update_nn_state(self) -> None:
        """Switch the correction on or off when its usefulness changes; record it in the activity log."""
        active = self.nn_enabled and self.correction.useful
        if active == self.nn_active:
            return
        self.nn_active = active
        raw, cor = self.correction.mae()
        try:
            from .activity import SRC_SYSTEM, activity_for
            from .i18n import fnum, msg

            log = activity_for(self.hass, self.entry.entry_id)
            if log is not None:
                pct = lambda v: fnum(v * 100, 1) if v is not None else "–"  # noqa: E731
                log.add(SRC_SYSTEM, "solar_nn_on" if active else "solar_nn_off",
                        msg("solar_nn_on" if active else "solar_nn_off",
                            d=self.correction.day_count, r=pct(raw), n=pct(cor)),
                        days=self.correction.day_count,
                        mae_raw_pct=round(raw * 100, 2) if raw is not None else None,
                        mae_nn_pct=round(cor * 100, 2) if cor is not None else None)
        except Exception:  # noqa: BLE001 - the log must never break the forecast
            _LOGGER.debug("Activity event could not be recorded", exc_info=True)

    def _evaluate_plant(self, now: datetime) -> None:
        """Plant model from quarters older than PLANT_DELAY (the satellite value must be there)."""
        p = self.plant
        limit = key(now - PLANT_DELAY)
        for k in sorted(self.measured):
            if k > limit:
                break
            if self.last_plant_eval is not None and k <= self.last_plant_eval:
                continue
            self.last_plant_eval = k
            t = from_key(k)
            y = self.measured[k]
            elev, az = geo.sun_position(t + QUARTER / 2, p.lat, p.lon)
            if elev < MIN_ELEV:
                continue
            # Plant: measured against the satellite irradiance.
            poa = self.satellite.get(k)
            if poa is not None and poa >= 150:
                om = self._om_weather(k)
                h = model_energy_per_kwp(p, t, poa, om[0], om[1], self.shading)
                if h > 0 and self.filter.update(y, h, k):
                    # Shading map from clear quarters only (satellite near clear sky).
                    cs_poa = geo.clear_sky_poa(t + QUARTER / 2, p.lat, p.lon, p.tilt, p.azimuth)
                    h0 = model_energy_per_kwp(p, t, poa, om[0], om[1], None)
                    if cs_poa > 0 and poa >= 0.6 * cs_poa and h0 > 0:
                        self.shading.add(az, elev, y / (self.filter.k * h0))

    def _om_weather(self, k: int) -> tuple[Optional[float], Optional[float]]:
        """Temperature and wind of a quarter from the newest Open-Meteo forecast that has it."""
        for c in range(len(LEADS)):
            v = self.archive["open_meteo"][c].get(k)
            if v and v[0]:
                return v[0][1], v[0][2]
        return None, None

    def _build_meta(self, now: datetime) -> None:
        """Meta forecast for the next 48 h from the newest forecast of each source."""
        p = self.plant
        start = geo.floor_quarter(now)
        meta: dict[int, dict[str, float]] = {}
        # Only green and yellow sources are used; red (not reachable) and switched-off ones are not.
        usable = [name for name in src.SOURCES if self.status(name, now) in ("green", "yellow")]
        for i in range(HORIZON_H * 4):
            t = start + i * QUARTER
            k = key(t)
            cs = geo.clear_sky_energy(t, p.lat, p.lon, p.tilt, p.azimuth, self.filter.k)
            if cs < 1e-4:
                meta[k] = {n: 0.0 for n in ("p10", "p25", "p50", "p75", "p90")}
                continue
            c = lead_class(max(0.0, (t - now).total_seconds() / 3600.0)) or 0
            fc = {name: self._energy(name, self.latest[name].get(k), t) for name in usable}
            stats = {name: self.stats[name][c] for name in src.SOURCES}
            out = combine(fc, stats, cs, self.stats["meta"][c])
            if out is not None:
                self._file("meta_raw", t, now, out["p50"])
                if self.nn_active:
                    elev, az = geo.sun_position(t + QUARTER / 2, p.lat, p.lon)
                    temp = ((self.latest["open_meteo"].get(k) or [None, None])[1]
                            if self.latest.get("open_meteo") else None)
                    out = res.apply(out, self.correction.predict(self._nn_input(t, out["p50"] / cs, elev, az, temp)), cs)
                meta[k] = out
                self._file("meta", t, now, out["p50"])
        self.meta = meta

    def status(self, name: str, now: Optional[datetime] = None) -> str:
        """Traffic light of a source: off, green (up to date), yellow (not up to date), red (not reachable).

        Yellow still delivers usable values (its forecast reaches into the future,
        last success within 24 h); red is not used for the meta forecast.
        """
        if not self.use.get(name):
            return "off"
        now = now or dt_util.utcnow()
        ok = self.ok_at.get(name)
        # Solcast is only asked in daylight and within its daily quota: before its first answer
        # (for example right after the setup in the evening) it waits instead of failing.
        if (name == "solcast" and self.errors.get(name) is None and not self._solcast_possible(now)
                and (ok is None or now - ok > YELLOW_AGE)):
            return "wait"
        if ok is None:
            return "red"
        age = now - ok
        green = GREEN_AGE[name]
        if name in ("solcast", "satellite"):
            elev, _ = geo.sun_position(now, self.plant.lat, self.plant.lon)
            if elev < -3:
                green = NIGHT_GREEN_AGE
        if age <= green:
            return "green"
        # No newer request was allowed (Solcast quota used up today, or night): still up to date.
        if name == "solcast" and age <= YELLOW_AGE and self.errors.get(name) is None and not self._solcast_possible(now):
            return "green"
        if name == "satellite":
            return "yellow" if age <= YELLOW_AGE else "red"
        # Usable only while the forecast still reaches at least 6 h ahead.
        ahead = key(now + timedelta(hours=6))
        if age <= YELLOW_AGE and any(k >= ahead for k in self.latest.get(name, {})):
            return "yellow"
        return "red"

    def has_data(self) -> bool:
        """True while at least one usable (green or yellow) source covers the coming hours."""
        now = dt_util.utcnow()
        now_k = key(now)
        return any(k >= now_k for name in src.SOURCES if self.status(name, now) in ("green", "yellow")
                   for k in self.latest[name])

    def _publish(self, now: datetime) -> None:
        """Hand the P50 power series to the forecast interface (used by grid charging).

        An external forecast sent with ``set_forecast`` within the last 6 hours is not
        overwritten; without any source data nothing is published.  The series ends
        at the first daylight quarter without a forecast (no invented zeros).
        """
        if self.forecast_input is None or not self.meta or not self.has_data():
            return
        current = getattr(self.forecast_input, "series", {}).get("pv_kw")
        if current is not None and current.source != "ampere_meta" and now - current.received < timedelta(hours=6):
            return
        keys = sorted(self.meta)
        values = []
        for k in range(keys[0], keys[-1] + 15, 15):
            m = self.meta.get(k)
            if m is None:
                break
            values.append(round(m["p50"] * 4.0, 3))
        if not values:
            return
        series = Series(start=from_key(keys[0]).astimezone(dt_util.DEFAULT_TIME_ZONE), step=QUARTER,
                        values=values, received=dt_util.now(), source="ampere_meta")
        self.hass.async_create_task(self.forecast_input.async_update({"pv_kw": series}))

    def low_at(self, moment: datetime) -> Optional[float]:
        """Cautious PV power (P25, kW) at a moment, for predictive grid charging (None without data)."""
        m = self.meta.get(key(geo.floor_quarter(moment))) if self.has_data() else None
        return round(m["p25"] * 4.0, 3) if m else None

    def blend_at(self, moment: datetime, caution: float) -> Optional[float]:
        """PV power (kW) between P25 (full caution) and P50, after the learned caution of grid charging."""
        from .misload import blend_pv

        m = self.meta.get(key(geo.floor_quarter(moment))) if self.has_data() else None
        if not m:
            return None
        v = blend_pv(m.get("p25"), m.get("p50"), caution)
        return round(v * 4.0, 3) if v is not None else None

    def _prune(self, now: datetime) -> None:
        """Drop archive and measurements older than KEEP_DAYS."""
        limit = key(now - timedelta(days=KEEP_DAYS))
        for name in self.archive:
            for c in range(len(LEADS)):
                self.archive[name][c] = {k: v for k, v in self.archive[name][c].items() if k >= limit}
        self.measured = {k: v for k, v in self.measured.items() if k >= limit}
        self.satellite = {k: v for k, v in self.satellite.items() if k >= limit}

    # ------------------------------------------------------------------ store
    def _to_store(self) -> dict[str, Any]:
        """Everything needed after a restart."""
        enc = lambda d: {str(k): v for k, v in d.items()}  # noqa: E731
        return {
            "archive": {n: [enc(c) for c in classes] for n, classes in self.archive.items()},
            "measured": enc(self.measured), "satellite": enc(self.satellite),
            "stats": {n: [s.as_dict() for s in st] for n, st in self.stats.items()},
            "filter": self.filter.as_dict(), "shading": self.shading.cells,
            "last_eval": self.last_eval, "last_plant_eval": self.last_plant_eval,
            "solcast_calls": self.solcast_calls, "geometry": self._geometry(),
            "fetched": {n: t.isoformat() if t else None for n, t in self.fetched.items()},
            "ok_at": {n: t.isoformat() if t else None for n, t in self.ok_at.items()},
            "errors": {n: e for n, e in self.errors.items() if e},
            "latest": {n: enc(v) for n, v in self.latest.items()},
            "residuals": self.residuals.cells, "correction": self.correction.as_dict(),
        }

    async def _async_load(self) -> None:
        """Restore the store; broken parts start empty (the forecast learns again)."""
        try:
            d = await self._store.async_load() or {}
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Solar forecast store unreadable, starting empty", exc_info=True)
            d = {}
        dec = lambda m: {int(k): v for k, v in (m or {}).items()}  # noqa: E731
        if d and d.get("geometry") != self._geometry():
            # Tilt, azimuth or peak power changed: what was learned no longer fits.
            _LOGGER.info("Solar forecast: module plane changed, learning again")
            # Solcast uses the rooftop stored at Solcast, so its forecast stays; the others are fetched again now.
            d = {"fetched": {"solcast": (d.get("fetched") or {}).get("solcast")},
                 "ok_at": {"solcast": (d.get("ok_at") or {}).get("solcast")},
                 "latest": {"solcast": (d.get("latest") or {}).get("solcast")},
                 "solcast_calls": d.get("solcast_calls")}
        try:
            for n in ("meta_raw",):
                classes = (d.get("archive") or {}).get(n) or [{}, {}, {}]
                self.archive[n] = [dec(c) for c in classes[:3]] + [{}] * (3 - len(classes[:3]))
            self.residuals = res.Residuals({str(c): [float(x) for x in v][:4]
                                            for c, v in (d.get("residuals") or {}).items() if len(v) >= 4})
            self.correction = res.Correction(d.get("correction"))
            for n in (*src.SOURCES, "meta"):
                classes = (d.get("archive") or {}).get(n) or [{}, {}, {}]
                self.archive[n] = [dec(c) for c in classes[:3]] + [{}] * (3 - len(classes[:3]))
                self.stats[n] = [Stat.from_dict(x) for x in ((d.get("stats") or {}).get(n) or [{}, {}, {}])[:3]]
                while len(self.stats[n]) < 3:
                    self.stats[n].append(Stat())
                self.latest[n] = dec((d.get("latest") or {}).get(n))
            self.measured = {k: float(v) for k, v in dec(d.get("measured")).items()}
            self.satellite = {k: float(v) for k, v in dec(d.get("satellite")).items()}
            self.filter = PlantFilter.from_dict(d.get("filter"), self.plant.kwp_nominal)
            self.shading = Shading({str(k): list(v) for k, v in (d.get("shading") or {}).items()})
            self.last_eval = d.get("last_eval")
            self.last_plant_eval = d.get("last_plant_eval")
            self.solcast_calls = dict(d.get("solcast_calls") or {})
            for n, t in (d.get("fetched") or {}).items():
                self.fetched[n] = dt_util.parse_datetime(t) if t else None
            for n, e in (d.get("errors") or {}).items():
                if n in self.errors and isinstance(e, str):
                    self.errors[n] = e[:200]
            if "ok_at" in d:
                for n, t in (d.get("ok_at") or {}).items():
                    self.ok_at[n] = dt_util.parse_datetime(t) if t else None
            else:
                # Store from before the status lights: a source with data counts as fetched at its last request.
                for n in self.ok_at:
                    has = bool(self.latest.get(n)) if n != "satellite" else bool(self.satellite)
                    if has and self.fetched.get(n) is not None:
                        self.ok_at[n] = self.fetched[n]
        except Exception:  # noqa: BLE001 - a broken store means: learn again
            _LOGGER.warning("Solar forecast store broken, starting empty", exc_info=True)
        # The correction state after a restart is not a change (no activity event).
        self.nn_active = self.nn_enabled and self.correction.useful

    def _geometry(self) -> list[float]:
        """Module plane and nominal peak power; a change resets the learned state."""
        return [self.plant.tilt, self.plant.azimuth, self.plant.kwp_nominal]

    # ------------------------------------------------------------------ view
    def quality(self) -> dict[str, Any]:
        """Per source and lead class: error (% of clear sky), bias factor, weight share, samples."""
        out: dict[str, Any] = {}
        now = dt_util.utcnow()
        for c, (a, b) in enumerate(LEADS):
            # Weight shares among the sources used right now (green or yellow).
            ws = {n: 1.0 / max(1e-4, self.stats[n][c].var) for n in src.SOURCES
                  if self.status(n, now) in ("green", "yellow")}
            total = sum(ws.values()) or 1.0
            out[f"{a}-{b}h"] = {
                n: {"error_pct": round(self.stats[n][c].var ** 0.5 * 100, 1), "factor": round(self.stats[n][c].a, 3),
                    "weight_pct": round(ws.get(n, 0.0) / total * 100, 1), "samples": self.stats[n][c].n}
                for n in src.SOURCES if self._active(n)
            }
        return out

    def learning(self) -> list[dict[str, Any]]:
        """Learning progress: error statistics per source, peak power, shading map and drift."""
        from . import learning as L

        out = []
        for name in src.SOURCES:
            if self._active(name):
                n = sum(min(s.n, L.SOURCE_SAMPLES) for s in self.stats[name]) / len(self.stats[name])
                out.append(L.item(f"src_{name}", n, L.SOURCE_SAMPLES, "values"))
        out.append(L.item("plant_kwp", min(self.filter.n, L.PLANT_SAMPLES), L.PLANT_SAMPLES, "values"))
        if self.sun_cells:
            done = sum(1 for c in self.sun_cells if (self.shading.cells.get(c) or [0, 0])[1] >= L.SHADING_MIN)
            out.append(L.item("shading", done, len(self.sun_cells), "cells"))
        days = (key(dt_util.utcnow()) - self.filter.first) / (60 * 24) if self.filter.first is not None else 0
        out.append(L.item("drift", min(max(0.0, days), L.DRIFT_DAYS), L.DRIFT_DAYS))
        out.append(L.item("residuals", min(self.correction.day_count, L.RESIDUAL_DAYS), L.RESIDUAL_DAYS))
        if self.nn_enabled:
            out.append(L.item("nn_correction", min(self.correction.day_count, res.NN_DAYS), res.NN_DAYS))
        return out

    def residual_view(self) -> dict[str, Any]:
        """Residual hints, all bins and the state of the correction (for the card)."""
        raw, cor = self.correction.mae()
        return {
            "hints": self.residuals.hints(),
            "bins": self.residuals.table(),
            "nn": {"enabled": self.nn_enabled, "active": self.nn_active, "days": self.correction.day_count,
                   "need_days": res.NN_DAYS, "samples": self.correction.n,
                   "mae_raw_pct": round(raw * 100, 1) if raw is not None else None,
                   "mae_nn_pct": round(cor * 100, 1) if cor is not None else None,
                   "gain_min_pct": round(res.GAIN_MIN * 100)},
        }

    def history(self, start: datetime, end: datetime) -> dict[str, Any]:
        """Measured power and what the forecasts said for an earlier period (kW per quarter, local ISO times).

        Covers the archive (KEEP_DAYS). Forecasts are the day-ahead values (6–24 h lead), else the
        short-term ones, as in the live chart; irradiance sources are converted with today's plant model.
        """
        local = lambda k: from_key(k).astimezone(dt_util.DEFAULT_TIME_ZONE).isoformat()  # noqa: E731
        ks, ke = key(start), key(end)
        inside = lambda k: ks <= k < ke  # noqa: E731
        measured = [[local(k), round(v * 4, 3)] for k, v in sorted(self.measured.items()) if inside(k)]

        def pick(name: str, k: int):
            a = self.archive.get(name) or [{}, {}]
            return a[1].get(k) or a[0].get(k)

        keys = sorted({k for c in self.archive["meta"][:2] for k in c if inside(k)})
        past = [[local(k), round(float(pick("meta", k)[0]) * 4, 3)] for k in keys if pick("meta", k) is not None]
        sources = {}
        for name in src.SOURCES:
            if not self._active(name):
                continue
            pts = []
            for k in sorted({k for c in self.archive[name][:2] for k in c if inside(k)}):
                v = pick(name, k)
                e = self._energy(name, v[0] if v else None, from_key(k))
                if e is not None:
                    pts.append([local(k), round(e * 4, 3)])
            sources[name] = pts
        oldest = min(self.measured) if self.measured else None
        return {"measured": measured, "forecast_past": past, "sources": sources,
                "oldest": local(oldest) if oldest is not None else None, "keep_days": KEEP_DAYS}

    def _active(self, name: str) -> bool:
        """Source switched on (Solcast: key and site entered)."""
        return bool(self.use.get(name))

    def energy_between(self, a: datetime, b: datetime, q: str = "p50") -> float:
        """Meta forecast energy (kWh) between two moments."""
        return round(sum(v[q] for k, v in self.meta.items() if a <= from_key(k) < b), 2)


class SolarForecastSensor(SensorEntity):
    """PV energy forecast of the next 24 h (P50) with series, band, quality and plant estimate."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "solar_forecast"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_icon = "mdi:solar-power-variant-outline"
    _unrecorded_attributes = frozenset({"series", "sources", "measured", "forecast_past", "quality", "errors", "status"})

    def __init__(self, ctl: SolarForecast, entry_id: str, device_info) -> None:
        """Set up the entity: controller, unique id and device."""
        self.ctl = ctl
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_solar_forecast"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Write the state after every cycle; enter itself as PV forecast sensor if the assistant asked for it."""
        self.async_on_remove(self.ctl.async_add_listener(self.async_write_ha_state))
        entry = self.ctl.entry
        if entry.data.get(CONF_PV_LINK_PENDING) and self.entity_id:
            data = {k: v for k, v in entry.data.items() if k != CONF_PV_LINK_PENDING}
            data[CONF_PV_FORECAST_ENTITY] = self.entity_id
            # Changes the entry once (no reload: the field is read live).
            self.hass.config_entries.async_update_entry(entry, data=data)

    @property
    def native_value(self) -> Optional[float]:
        """P50 energy of the next 24 h."""
        if not self.ctl.meta or not self.ctl.has_data():
            return None
        now = dt_util.utcnow()
        return self.ctl.energy_between(now, now + timedelta(hours=24))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Series for the card (15 min, kW), sources, measurement and learning state."""
        c = self.ctl
        now = dt_util.utcnow()
        local = lambda k: from_key(k).astimezone(dt_util.DEFAULT_TIME_ZONE).isoformat()  # noqa: E731
        series = [[local(k), round(v["p10"] * 4, 3), round(v["p50"] * 4, 3), round(v["p90"] * 4, 3)]
                  for k, v in sorted(c.meta.items())]
        sources = {}
        for name in src.SOURCES:
            if not c._active(name):
                continue
            pts = []
            for k in sorted(c.latest[name]):
                e = c._energy(name, c.latest[name][k], from_key(k))
                if e is not None:
                    pts.append([local(k), round(e * 4, 3)])
            sources[name] = pts
        since = key(now - timedelta(hours=48))
        measured = [[local(k), round(v * 4, 3)] for k, v in sorted(c.measured.items()) if k >= since]
        # What the meta forecast said for the past quarters: the day-ahead value (6–24 h lead), else the short-term one.
        past = []
        for k in sorted(c.measured):
            if k < since or k >= key(now):
                continue
            m = c.archive["meta"][1].get(k) or c.archive["meta"][0].get(k)
            if m is not None:
                past.append([local(k), round(float(m[0]) * 4, 3)])
        midnight = dt_util.start_of_local_day()
        # Today: measured so far plus the forecast for the rest of the day.
        done_today = sum(v for k, v in c.measured.items() if key(midnight) <= k < key(now))
        return {
            "ampere_solar": True,
            "series": series, "sources": sources, "measured": measured, "forecast_past": past,
            "today_kwh": round(done_today + c.energy_between(now, midnight + timedelta(days=1)), 2),
            "today_rest_kwh": c.energy_between(now, midnight + timedelta(days=1)),
            "tomorrow_kwh": c.energy_between(midnight + timedelta(days=1), midnight + timedelta(days=2)),
            "quality": c.quality(),
            "kwp_effective": round(c.filter.k, 3), "kwp_sigma": round(c.filter.k_sigma, 3),
            "kwp_nominal": c.plant.kwp_nominal,
            "drift_pct_per_year": round(c.filter.drift_per_year, 2) if c.filter.drift_per_year is not None else None,
            "plant_samples": c.filter.n, "plant_rejected": c.filter.rejected,
            "tilt": c.plant.tilt, "azimuth": c.plant.azimuth,
            "errors": {n: e for n, e in c.errors.items() if e},
            "learning": c.learning(),
            "residual": c.residual_view(),
            "status": {n: {"state": c.status(n, now), "updated": c.ok_at[n].isoformat() if c.ok_at.get(n) else None,
                           "error": c.errors.get(n)} for n in (*src.SOURCES, "satellite")},
            "fetched": {n: t.isoformat() if t else None for n, t in c.fetched.items()},
        }


class SolarPeakPowerSensor(SensorEntity):
    """Effective peak power from the Kalman filter (recorded, for the long-term trend)."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "solar_kwp"
    _attr_native_unit_of_measurement = "kWp"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:solar-panel"

    def __init__(self, ctl: SolarForecast, entry_id: str, device_info) -> None:
        """Set up the entity: controller, unique id and device."""
        self.ctl = ctl
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_solar_kwp"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Write the state after every cycle."""
        self.async_on_remove(self.ctl.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> Optional[float]:
        """Estimated effective peak power (kWp)."""
        return round(self.ctl.filter.k, 3)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Uncertainty, drift and samples."""
        f = self.ctl.filter
        drift = f.drift_per_year
        return {"sigma_kwp": round(f.k_sigma, 3), "drift_pct_per_year": round(drift, 2) if drift is not None else None,
                "samples": f.n, "rejected": f.rejected, "nominal_kwp": self.ctl.plant.kwp_nominal}


def async_register_ws(hass) -> None:
    """WebSocket command for the solar card: an earlier period from the archive (read only)."""
    from homeassistant.components import websocket_api
    from homeassistant.core import callback
    import voluptuous as vol
    from homeassistant.helpers import entity_registry as er

    if hass.data.get(f"{DOMAIN}_solar_ws"):
        return
    hass.data[f"{DOMAIN}_solar_ws"] = True

    @websocket_api.websocket_command({
        vol.Required("type"): f"{DOMAIN}/solar_history",
        vol.Required("entity_id"): str,
        vol.Required("start"): str,
        vol.Required("end"): str,
    })
    @callback
    def ws_history(hass, connection, msg) -> None:
        ent = er.async_get(hass).async_get(msg["entity_id"])
        solar = (hass.data.get(DOMAIN, {}).get(ent.config_entry_id) or {}).get("solar") if ent else None
        start, end = dt_util.parse_datetime(msg["start"]), dt_util.parse_datetime(msg["end"])
        if solar is None or start is None or end is None or end <= start or end - start > timedelta(days=7):
            connection.send_error(msg["id"], "invalid", "unknown solar sensor or invalid period")
            return
        connection.send_result(msg["id"], solar.history(start, end))

    websocket_api.async_register_command(hass, ws_history)
