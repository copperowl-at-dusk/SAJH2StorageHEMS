"""Own price forecast (R05) in Home Assistant: data, schedule, sensor and switches.

Sources (only with the switch "Price forecast from the internet", default on):
* Open-Meteo weather forecast and historical forecasts for a few locations in Germany
  (wind at 80 m, shortwave radiation, temperature) – open-meteo.com, free for non-commercial use.
* Day-ahead spot prices DE-LU for training – api.energy-charts.info (Fraunhofer ISE),
  data Bundesnetzagentur | SMARD.de, CC BY 4.0.

Without the internet (switch off, no connection, service down) the estimate falls back to the
own recorded tariff prices (profile per type of day and hour), then to "tomorrow like today".
The estimate is shown from the start; it acts on grid charging only with the switch
"Use price forecast in the plan" (default off) and only once its quality is proven
(at least 14 days, smaller error than "tomorrow like today").
"""

from __future__ import annotations

import logging
import time as _time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Optional

from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .control_entity import async_check_user
from .price_model import Knn, Quality, TariffMap, Weather, end_value, estimate, features

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
TICK = timedelta(minutes=15)
WEATHER_EVERY = timedelta(hours=3)
RETRY_AFTER = timedelta(hours=1)
TRAIN_DAYS_FIRST = 90
HISTORY_DAYS = 60
HORIZON_H = 48
TIMEOUT_S = 25
TIMEOUT_HISTORY_S = 60     # archive answers for many places and days take longer
TRAIN_CHUNK_DAYS = 15      # training data in portions: small answers, progress kept after each one
# Energy-Charts licenses day-ahead prices per bidding zone and names the licence in the answer
# (``license_info``); the credit shows that text. Open-Meteo: CC BY 4.0, credit with a link.
SPOT_CREDIT = "Energy-Charts.info (Fraunhofer ISE)"
WEATHER_CREDIT = "Weather data by Open-Meteo.com (CC BY 4.0)"
WEATHER_LINK = "https://open-meteo.com/"

# Wind: North and Baltic Sea coast and the windy middle; solar and temperature: all points.
WIND_POINTS = ((54.5, 8.9), (53.4, 7.2), (54.1, 12.1), (52.1, 11.6), (53.6, 10.0))
SUN_POINTS = ((48.0, 7.8), (48.1, 11.6), (51.3, 12.4), (52.4, 9.7), (50.1, 8.7))
POINTS = WIND_POINTS + SUN_POINTS
HOURLY = "wind_speed_80m,shortwave_radiation,temperature_2m"
URL_FORECAST = "https://api.open-meteo.com/v1/forecast"
URL_HISTORY = "https://historical-forecast-api.open-meteo.com/v1/forecast"
URL_SPOT = "https://api.energy-charts.info/price"


def _hour(t: datetime) -> datetime:
    return t.replace(minute=0, second=0, microsecond=0)


STEP_NAMES = {"weather_forecast": "Open-Meteo forecast", "spot_prices": "Energy-Charts prices",
              "weather_history": "Open-Meteo history", "training": "training"}


class _Step(Exception):
    """An error of one fetch step; its text names the step."""

    def __init__(self, step: str, err: BaseException) -> None:
        msg = f"{type(err).__name__}: {err}" if str(err) else type(err).__name__
        super().__init__(f"{STEP_NAMES.get(step, step)}: {msg}")
        self.step = step


def parse_weather(payload: Any) -> dict[str, Weather]:
    """Open-Meteo answer (one object per location, or a list) → UTC ISO hour → mean weather."""
    locs = payload if isinstance(payload, list) else [payload]
    acc: dict[str, list[list[float]]] = {}
    for i, loc in enumerate(locs):
        hourly = (loc or {}).get("hourly") or {}
        times = hourly.get("time") or []
        wind = hourly.get("wind_speed_80m") or []
        sun = hourly.get("shortwave_radiation") or []
        temp = hourly.get("temperature_2m") or []
        for j, t in enumerate(times):
            try:
                key = datetime.fromisoformat(str(t)).replace(tzinfo=timezone.utc).isoformat()
            except ValueError:
                continue
            a = acc.setdefault(key, [[], [], []])
            if i < len(WIND_POINTS) and j < len(wind) and isinstance(wind[j], (int, float)):
                a[0].append(float(wind[j]) / 3.6)            # km/h → m/s
            if j < len(sun) and isinstance(sun[j], (int, float)):
                a[1].append(float(sun[j]))
            if j < len(temp) and isinstance(temp[j], (int, float)):
                a[2].append(float(temp[j]))
    mean = lambda v: sum(v) / len(v) if v else None  # noqa: E731
    return {k: Weather(mean(v[0]), mean(v[1]), mean(v[2])) for k, v in acc.items()}


def spot_license(payload: Any) -> Optional[str]:
    """Licence text of an Energy-Charts answer (``license_info``), shortened; None if missing."""
    txt = (payload or {}).get("license_info") if isinstance(payload, dict) else None
    return str(txt).strip()[:200] if txt else None


def parse_spot(payload: Any) -> dict[str, float]:
    """Energy-Charts /price (EUR/MWh, unix seconds; hourly or 15 min) → UTC ISO hour → ct/kWh (hourly mean)."""
    unit = str((payload or {}).get("unit") or "EUR / MWh").replace(" ", "").upper() if isinstance(payload, dict) else ""
    if unit and unit != "EUR/MWH":
        return {}                                            # unknown unit: better no data than wrong data
    secs = (payload or {}).get("unix_seconds") or []
    prices = (payload or {}).get("price") or []
    acc: dict[str, list[float]] = {}
    for s, p in zip(secs, prices):
        if not isinstance(p, (int, float)):
            continue
        key = _hour(datetime.fromtimestamp(int(s), tz=timezone.utc)).isoformat()
        acc.setdefault(key, []).append(float(p) / 10.0)     # EUR/MWh → ct/kWh
    return {k: sum(v) / len(v) for k, v in acc.items()}


class PriceForecastModel:
    """Keeps the data, refreshes it and computes the estimate beyond the known prices."""

    def __init__(self, hass, entry, gridcharge) -> None:
        self.hass, self.entry, self.gridcharge = hass, entry, gridcharge
        self._store = Store(hass, STORE_VERSION, f"{DOMAIN}.price_forecast_{entry.entry_id}")
        self.history: dict[str, float] = {}          # UTC ISO hour → own tariff price (ct/kWh)
        self.knn = Knn()
        self.tmap = TariffMap()
        self.quality = Quality()
        self.weather: dict[str, Weather] = {}        # UTC ISO hour → weather forecast
        self.spot: dict[str, float] = {}             # UTC ISO hour → spot (recent, for the tariff relation)
        self.use_internet = True
        self.use_in_plan = False
        self.trained_until: Optional[str] = None     # last day (UTC date) in the KNN
        self.spot_license: Optional[str] = None      # licence text Energy-Charts sent with the prices
        self.points: list[tuple[datetime, float, float, float, str]] = []
        self.internet_ok: Optional[bool] = None
        self.last_error: Optional[str] = None
        self._weather_at: Optional[datetime] = None
        self._retry_at: Optional[datetime] = None
        self._busy = False
        self._listeners: list[Callable[[], None]] = []
        self._unsub = None

    # ---------------------------------------------------------------- setup
    async def async_setup(self) -> None:
        try:
            d = await self._store.async_load() or {}
            self.history = {str(k): float(v) for k, v in (d.get("history") or {}).items()}
            self.knn.samples = [(s[0], tuple(s[1]), float(s[2])) for s in d.get("knn") or []]
            self.tmap.pairs = [(p[0], float(p[1]), float(p[2])) for p in d.get("tmap") or []]
            self.quality.made = {k: (float(v[0]), str(v[1])) for k, v in (d.get("made") or {}).items()}
            self.quality.errors = [(e[0], float(e[1]), float(e[2])) for e in d.get("errors") or []]
            self.use_internet = bool(d.get("use_internet", True))
            self.use_in_plan = bool(d.get("use_in_plan", False))
            self.trained_until = d.get("trained_until")
            self.spot_license = d.get("spot_license")
        except Exception:  # noqa: BLE001 - a broken store starts empty
            _LOGGER.warning("Price forecast store unreadable, starting empty", exc_info=True)
        self._unsub = async_track_time_interval(self.hass, self._async_tick, TICK)
        self.entry.async_create_background_task(self.hass, self._async_tick(), "price forecast start")

    async def async_unload(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None
        await self._store.async_save(self._data())

    def _data(self) -> dict[str, Any]:
        return {"history": self.history, "knn": [[s[0], list(s[1]), s[2]] for s in self.knn.samples],
                "tmap": [list(p) for p in self.tmap.pairs], "made": {k: list(v) for k, v in self.quality.made.items()},
                "errors": [list(e) for e in self.quality.errors], "use_internet": self.use_internet,
                "use_in_plan": self.use_in_plan, "trained_until": self.trained_until,
                "spot_license": self.spot_license}

    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb) if cb in self._listeners else None

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    # ---------------------------------------------------------------- switches
    async def async_set_internet(self, on: bool) -> None:
        self.use_internet = bool(on)
        self._retry_at = None
        await self._store.async_save(self._data())
        self.entry.async_create_background_task(self.hass, self._async_tick(), "price forecast refresh")
        self._notify()

    async def async_set_plan(self, on: bool) -> None:
        self.use_in_plan = bool(on)
        await self._store.async_save(self._data())
        self._notify()

    # ---------------------------------------------------------------- data
    def _record_known(self) -> Optional[datetime]:
        """Own tariff prices from the grid charging (hourly means); returns the end of the known prices."""
        slots = list(getattr(self.gridcharge, "slots", None) or [])
        if not slots:
            return None
        acc: dict[str, list[float]] = {}
        for s in slots:
            key = _hour(s.start.astimezone(timezone.utc)).isoformat()
            acc.setdefault(key, []).append(float(s.price))
        base_of = lambda iso: self.history.get((datetime.fromisoformat(iso) - timedelta(days=1)).isoformat())  # noqa: E731
        for key, vals in acc.items():
            price = sum(vals) / len(vals)
            if key not in self.history:
                self.quality.score(key, price, base_of(key))
            self.history[key] = round(price, 3)
            if key in self.spot:
                self.tmap.add(datetime.fromisoformat(key), self.spot[key], price)
        cut = (dt_util.utcnow() - timedelta(days=HISTORY_DAYS)).isoformat()
        self.history = {k: v for k, v in self.history.items() if k >= cut}
        return max(s.end for s in slots)

    async def _get_json(self, url: str, params: dict[str, Any], timeout: float = TIMEOUT_S) -> Any:
        from homeassistant.helpers.aiohttp_client import async_get_clientsession
        import aiohttp

        session = async_get_clientsession(self.hass)
        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=timeout),
                               allow_redirects=False) as resp:
            if resp.status != 200:
                raise RuntimeError(f"{url.split('/')[2]}: HTTP {resp.status}")
            if int(resp.headers.get("Content-Length") or 0) > 4_000_000:
                raise RuntimeError("answer too large")
            return await resp.json(content_type=None)

    def _loc_params(self) -> dict[str, Any]:
        return {"latitude": ",".join(str(p[0]) for p in POINTS), "longitude": ",".join(str(p[1]) for p in POINTS),
                "hourly": HOURLY, "timezone": "UTC"}

    async def _async_fetch(self, now: datetime) -> None:
        """Weather forecast every 3 h, training data once a day (only with the internet switch)."""
        if not self.use_internet or (self._retry_at and now < self._retry_at):
            return
        step = "weather_forecast"
        try:
            if self._weather_at is None or now - self._weather_at >= WEATHER_EVERY:
                wx = parse_weather(await self._get_json(URL_FORECAST, {**self._loc_params(), "forecast_days": 3,
                                                                       "past_days": 1}))
                if not wx:
                    raise RuntimeError("no usable weather data in the answer")
                self.weather = wx
                self._weather_at = now
            yesterday = (dt_util.utcnow() - timedelta(days=1)).date()
            step = "training"
            # Training in portions of TRAIN_CHUNK_DAYS; each finished portion is kept.
            while self.trained_until is None or self.trained_until < yesterday.isoformat():
                start = (date.fromisoformat(self.trained_until) + timedelta(days=1)) if self.trained_until \
                    else yesterday - timedelta(days=TRAIN_DAYS_FIRST - 1)
                start = max(start, yesterday - timedelta(days=TRAIN_DAYS_FIRST - 1))
                end = min(yesterday, start + timedelta(days=TRAIN_CHUNK_DAYS - 1))
                await self._async_train(start, end)
                self._store.async_delay_save(self._data, 5)
            self.internet_ok, self.last_error, self._retry_at = True, None, None
        except Exception as err:  # noqa: BLE001 - no internet: the fallback takes over
            # Step and error type: a timeout has no message of its own.
            if isinstance(err, _Step):
                text = str(err)
            else:
                text = STEP_NAMES.get(step, step) + ": " + (f"{type(err).__name__}: {err}" if str(err) else type(err).__name__)
            self.internet_ok, self.last_error = False, text[:160]
            self._retry_at = now + RETRY_AFTER
            _LOGGER.info("Price forecast: internet data not available (%s); using own prices", self.last_error)

    async def _async_train(self, start: date, end: date) -> None:
        """Spot prices and the weather forecasts of those days → KNN samples (raises with the step name set)."""
        s_unix = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp())
        e_unix = int(datetime(end.year, end.month, end.day, 23, 59, tzinfo=timezone.utc).timestamp())
        try:
            answer = await self._get_json(URL_SPOT, {"bzn": "DE-LU", "start": s_unix, "end": e_unix})
        except Exception as err:  # noqa: BLE001
            raise _Step("spot_prices", err) from err
        spot = parse_spot(answer)
        if not spot:
            raise _Step("spot_prices", RuntimeError("no prices in the answer"))
        self.spot_license = spot_license(answer) or self.spot_license
        try:
            wx = parse_weather(await self._get_json(URL_HISTORY, {**self._loc_params(), "start_date": start.isoformat(),
                                                                 "end_date": end.isoformat()},
                                                    timeout=TIMEOUT_HISTORY_S))
        except Exception as err:  # noqa: BLE001
            raise _Step("weather_history", err) from err
        added = 0
        for key, ct in spot.items():
            w = wx.get(key)
            if w is None:
                continue
            t = datetime.fromisoformat(key)
            feat = features(dt_util.as_local(t), w)
            if feat is not None:
                self.knn.add(t, feat, ct)
                added += 1
        self.spot = {**{k: v for k, v in self.spot.items() if k >= (start - timedelta(days=30)).isoformat()}, **spot}
        for key, ct in spot.items():
            if key in self.history:
                self.tmap.add(datetime.fromisoformat(key), ct, self.history[key])
        self.trained_until = end.isoformat()
        _LOGGER.info("Price forecast: %s hours learned (%s – %s)", added, start, end)

    # ---------------------------------------------------------------- forecast
    def _compute(self, known_end: Optional[datetime]) -> None:
        now = dt_util.utcnow()
        start = _hour(known_end.astimezone(timezone.utc)) if known_end else _hour(now) + timedelta(hours=1)
        stop = _hour(now) + timedelta(hours=HORIZON_H)
        today = dt_util.now().date()
        pts = []
        hist = self._local_history()
        t = start
        while t < stop:
            key = t.isoformat()
            local = dt_util.as_local(t)
            e = estimate(local, today, hist, self.knn, self.tmap, self.weather.get(key))
            if e is not None:
                pts.append((local, e[0], e[1], e[2], e[3]))
                self.quality.remember(key, e[1], e[3])
            t += timedelta(hours=1)
        self.points = pts
        self.quality.trim(today)

    def _local_history(self) -> dict[str, float]:
        """History with local-time keys (the profile works in local hours)."""
        out = {}
        for k, v in self.history.items():
            out[dt_util.as_local(datetime.fromisoformat(k)).isoformat()] = v
        return out

    async def _async_tick(self, _now: Any = None) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            now = dt_util.utcnow()
            known_end = self._record_known()
            await self._async_fetch(now)
            await self.hass.async_add_executor_job(self._compute, known_end)
            self._store.async_delay_save(self._data, 60)
            self._notify()
        except Exception:  # noqa: BLE001 - the forecast is optional
            _LOGGER.warning("Price forecast failed", exc_info=True)
        finally:
            self._busy = False

    # ---------------------------------------------------------------- use
    def source(self) -> str:
        srcs = {p[4] for p in self.points}
        for s in ("model", "profile", "yesterday"):
            if s in srcs:
                return s
        return "none"

    def plan_est_slots(self, known_end: Optional[datetime]) -> list[Any]:
        """Cautious estimated prices (P10, hourly) after the known prices for the plan, or [].

        Only with the switch on and the quality proven (14 days, better than "tomorrow like today").
        Grid charging still happens only in intervals with a known price.
        """
        if not self.use_in_plan or known_end is None or not self.quality.summary()["ok"]:
            return []
        from .gridcharge_plan import PriceSlot

        return [PriceSlot(p[0], p[0] + timedelta(hours=1), p[1]) for p in self.points if p[0] >= known_end]

    def plan_end_value(self, known_end: Optional[datetime]) -> Optional[float]:
        """Cautious mean value of the first 12 h after the known prices (shown in the card)."""
        return end_value(self.points, known_end) if known_end is not None else None

    def attribution(self) -> str:
        """Data credit: Energy-Charts with the licence it sent, and Open-Meteo."""
        spot = f"{SPOT_CREDIT}: {self.spot_license}" if self.spot_license else SPOT_CREDIT
        return f"{spot} · {WEATHER_CREDIT}"

    def attributes(self) -> dict[str, Any]:
        q = self.quality.summary()
        return {
            "ampere_price_forecast": True,
            "points": [[p[0].isoformat(), p[1], p[2], p[3], p[4]] for p in self.points],
            "source": self.source(), "use_internet": self.use_internet, "use_in_plan": self.use_in_plan,
            "internet_ok": self.internet_ok, "last_error": self.last_error,
            "quality_days": q["days"], "mae_ct": q["mae"], "mae_base_ct": q["mae_base"], "quality_ok": q["ok"],
            "trained_days": self.knn.days, "tariff_relation": [round(x, 3) for x in self.tmap.coef()],
            "tariff_pairs": len(self.tmap.pairs), "own_price_days": len({k[:10] for k in self.history}),
            "attribution": self.attribution(),
            "spot_license": self.spot_license, "weather_link": WEATHER_LINK,
        }


class PriceForecastSensor(SensorEntity):
    """Median estimate of the first hour beyond the known prices; the curve is in the attributes."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "price_forecast"
    _attr_icon = "mdi:chart-bell-curve-cumulative"
    _attr_native_unit_of_measurement = "ct/kWh"
    _attr_suggested_display_precision = 1

    def __init__(self, model: PriceForecastModel, entry_id: str, device_info: dict[str, Any]) -> None:
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_price_forecast"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> Optional[float]:
        return self.model.points[0][2] if self.model.points else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.model.attributes()


class _PriceSwitch(SwitchEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, model: PriceForecastModel, entry_id: str, device_info: dict[str, Any], key: str) -> None:
        self.model = model
        self._attr_translation_key = key
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{key}"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))


class PriceInternetSwitch(_PriceSwitch):
    """On: weather and spot prices from the internet (otherwise only the own prices)."""

    _attr_icon = "mdi:web"

    def __init__(self, model, entry_id, device_info) -> None:
        super().__init__(model, entry_id, device_info, "price_forecast_internet")

    @property
    def is_on(self) -> bool:
        return self.model.use_internet

    async def async_turn_on(self, **kwargs) -> None:
        await async_check_user(self)
        await self.model.async_set_internet(True)

    async def async_turn_off(self, **kwargs) -> None:
        await async_check_user(self)
        await self.model.async_set_internet(False)


class PricePlanSwitch(_PriceSwitch):
    """On: grid charging values stored energy at the end of the known prices with the cautious estimate."""

    _attr_icon = "mdi:chart-timeline-variant-shimmer"

    def __init__(self, model, entry_id, device_info) -> None:
        super().__init__(model, entry_id, device_info, "price_forecast_plan")

    @property
    def is_on(self) -> bool:
        return self.model.use_in_plan

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"quality_ok": self.model.quality.summary()["ok"]}

    async def async_turn_on(self, **kwargs) -> None:
        await async_check_user(self)
        await self.model.async_set_plan(True)

    async def async_turn_off(self, **kwargs) -> None:
        await async_check_user(self)
        await self.model.async_set_plan(False)
