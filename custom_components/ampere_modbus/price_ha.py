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
from .price_model import (FEATURE_VERSION, QUALITY_MIN_DAYS, Knn, Quality, TariffMap, Weather, backtest, end_value,
                          estimate, features, level_offset, model_estimate)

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
QUALITY_VERSION = 2        # model of the live check (2: features v2 + level correction, 3.13); a change restarts it
LEVEL_HOURS = 36           # known hours before the estimate used for the level correction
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
# Fallback for spot prices: SMARD of the Bundesnetzagentur (filter 4169 = day-ahead price DE-LU, weekly files).
URL_SMARD = "https://www.smard.de/app/chart_data/4169/DE-LU/"
SMARD_LICENSE = "CC BY 4.0, Bundesnetzagentur | SMARD.de"
TIMEOUT_SPOT_S = 60


def _hour(t: datetime) -> datetime:
    return t.replace(minute=0, second=0, microsecond=0)


def _short(err: Optional[BaseException]) -> str:
    """Error type and text in one short line (a timeout has no text of its own)."""
    if err is None:
        return "–"
    return (f"{type(err).__name__}: {err}" if str(err) else type(err).__name__)[:120]


STEP_NAMES = {"weather_forecast": "Open-Meteo forecast", "spot_prices": "Spot prices",
              "weather_history": "Open-Meteo history", "training": "training"}


class _Step(Exception):
    """An error of one fetch step; its text names the step."""

    def __init__(self, step: str, err: Optional[BaseException], text: Optional[str] = None) -> None:
        msg = text if text is not None else _short(err)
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


def parse_smard(payload: Any) -> dict[str, float]:
    """SMARD time series ({"series": [[ms, EUR/MWh or null], …]}) → UTC ISO hour → ct/kWh (hourly mean)."""
    rows = (payload or {}).get("series") if isinstance(payload, dict) else None
    acc: dict[str, list[float]] = {}
    for row in rows or []:
        if not isinstance(row, (list, tuple)) or len(row) < 2 or not isinstance(row[1], (int, float)):
            continue
        key = _hour(datetime.fromtimestamp(int(row[0]) / 1000.0, tz=timezone.utc)).isoformat()
        acc.setdefault(key, []).append(float(row[1]) / 10.0)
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
        # Last logged states (activity log only on a change, not on every tick or retry).
        self._logged_error: Optional[str] = None
        self._logged_ok: Optional[bool] = None
        self._logged_source: Optional[str] = None
        self._logged_quality: Optional[bool] = None
        self.trained_until: Optional[str] = None     # last day (UTC date) in the KNN
        self.spot_license: Optional[str] = None      # licence text Energy-Charts sent with the prices
        self.spot_source: Optional[str] = None       # "energy-charts" or "smard" (last successful source)
        self.level_offset = 0.0                      # level correction of the weather model (ct/kWh)
        self.level_hours = 0                         # known hours behind it
        self._logged_level: Optional[float] = None
        self._retrain_reason: Optional[str] = None
        self._quality_reset: int = 0          # live checks dropped at start (model changed), for the log
        self._spot_at: Optional[datetime] = None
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
            if d.get("feature_version") != FEATURE_VERSION and self.knn.samples:
                # New features: learn again (the stored samples lack them); about six portions.
                self._retrain_reason = f"features v{d.get('feature_version') or 1} → v{FEATURE_VERSION}"
                self.knn.samples = []
                d["trained_until"] = None
                d["backtest"] = None
                d["quality_version"] = None
            self.tmap.pairs = [(p[0], float(p[1]), float(p[2])) for p in d.get("tmap") or []]
            self.quality.made = {k: (float(v[0]), str(v[1])) for k, v in (d.get("made") or {}).items()}
            self.quality.errors = [(e[0], float(e[1]), float(e[2]), str(e[3]) if len(e) > 3 else "unknown")
                                   for e in d.get("errors") or []]
            if d.get("quality_version") != QUALITY_VERSION and (self.quality.errors or self.quality.made):
                # The model changed: comparisons of the old model would veto or approve the new one.
                self._quality_reset = len(self.quality.errors)
                self.quality.errors, self.quality.made = [], {}
            bt = d.get("backtest")
            self.quality.backtest = bt if isinstance(bt, dict) else None
            self.use_internet = bool(d.get("use_internet", True))
            self.use_in_plan = bool(d.get("use_in_plan", False))
            self.trained_until = d.get("trained_until")
            self.spot_license = d.get("spot_license")
            self.spot_source = d.get("spot_source")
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
                "spot_license": self.spot_license, "spot_source": self.spot_source,
                "backtest": self.quality.backtest, "feature_version": FEATURE_VERSION,
                "quality_version": QUALITY_VERSION}

    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb) if cb in self._listeners else None

    def _log(self, kind: str, *parts: Any, **data: Any) -> None:
        """Record an event of the price forecast in the activity log (never raises)."""
        try:
            from .activity import SRC_SYSTEM, activity_for

            log = activity_for(self.hass, self.entry.entry_id)
            if log is not None:
                log.add(SRC_SYSTEM, kind, *parts, **data)
        except Exception:  # noqa: BLE001 - the log must never break the forecast
            _LOGGER.debug("Activity event could not be recorded", exc_info=True)

    def _log_changes(self) -> None:
        """Log what changed since the last tick: internet state, source level, proven quality."""
        from .i18n import msg

        if self.internet_ok is False and self.last_error != self._logged_error:
            retry = dt_util.as_local(self._retry_at).strftime("%H:%M") if self._retry_at else "–"
            self._log("price_fetch_error", msg("pf_fetch_error", error=self.last_error or "–", at=retry),
                      error=self.last_error, retry_at=retry, trained_days=self.knn.days, source=self.source())
            self._logged_error, self._logged_ok = self.last_error, False
        elif self.internet_ok is True and self._logged_ok is not True:
            self._log("price_fetch_ok", msg("pf_fetch_ok", d=self.knn.days),
                      trained_days=self.knn.days, tariff_pairs=len(self.tmap.pairs))
            self._logged_error, self._logged_ok = None, True
        if self._quality_reset:
            self._log("price_quality_reset", msg("pf_quality_reset", n=self._quality_reset), removed_checks=self._quality_reset)
            self._quality_reset = 0
        if self._retrain_reason:
            self._log("price_retrain", msg("pf_retrain", why=self._retrain_reason), reason=self._retrain_reason)
            self._retrain_reason = None
        if self.level_hours and (self._logged_level is None or abs(self.level_offset - self._logged_level) >= 1.0):
            a, b = self.tmap.coef()
            self._log("price_level", msg("pf_level", o=f"{self.level_offset:+.1f}", n=self.level_hours,
                                         a=round(a, 1), b=round(b, 2), p=len(self.tmap.pairs)),
                      level_offset_ct=self.level_offset, level_hours=self.level_hours,
                      tariff_a=round(a, 2), tariff_b=round(b, 3), tariff_pairs=len(self.tmap.pairs))
            self._logged_level = self.level_offset
        src = self.source()
        if src != self._logged_source:
            if self._logged_source is not None:
                self._log("price_source", msg("pf_source", frm=msg("pf_src_" + self._logged_source),
                                              to=msg("pf_src_" + src)),
                          frm=self._logged_source, to=src, trained_days=self.knn.days)
            self._logged_source = src
        q = self.quality.summary()
        if q["ok"] != self._logged_quality:
            if self._logged_quality is not None or q["ok"]:
                bt = q["basis"] == "backtest"
                d = q["bt_days"] if bt else q["days"]
                m = q["bt_mae"] if bt else q["mae"]
                b = q["bt_mae_base"] if bt else q["mae_base"]
                self._log("price_quality", msg(("pf_quality_ok_bt" if bt else "pf_quality_ok") if q["ok"] else "pf_quality_lost",
                                               d=d, m=m if m is not None else "–", b=b if b is not None else "–"),
                          ok=q["ok"], basis=q["basis"], days=q["days"], mae_ct=q["mae"], mae_base_ct=q["mae_base"],
                          bt_days=q["bt_days"], veto=q["veto"], use_in_plan=self.use_in_plan)
            self._logged_quality = q["ok"]

    async def _async_backtest(self) -> None:
        """Backtest on the learned days once per learned day (after training), off the event loop."""
        bt = self.quality.backtest or {}
        if self.knn.days < QUALITY_MIN_DAYS + 2:
            self.quality.backtest = None          # too few learned days (e.g. after a reset): no approval
            return
        if bt.get("until") == self.trained_until:
            return
        from .i18n import msg

        slope = self.tmap.coef()[1]
        try:
            result = await self.hass.async_add_executor_job(backtest, self.knn, slope)
        except Exception:  # noqa: BLE001 - the forecast goes on without a backtest
            _LOGGER.warning("Price forecast backtest failed", exc_info=True)
            self.quality.backtest = {"days": 0, "mae": None, "mae_base": None, "ok": False, "until": self.trained_until}
            return
        result["until"] = self.trained_until
        first = not bt
        self.quality.backtest = result
        if first or bool(bt.get("ok")) != result["ok"]:
            self._log("price_backtest", msg("pf_backtest_ok" if result["ok"] else "pf_backtest_bad",
                                            d=result["days"], m=result["mae"] if result["mae"] is not None else "–",
                                            b=result["mae_base"] if result["mae_base"] is not None else "–"),
                      ok=result["ok"], days=result["days"], mae_ct=result["mae"], mae_base_ct=result["mae_base"])

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    # ---------------------------------------------------------------- switches
    async def async_set_internet(self, on: bool) -> None:
        from .i18n import msg

        if bool(on) != self.use_internet:
            self._log("price_setting", msg("pf_set_internet_on" if on else "pf_set_internet_off"),
                      key="price_forecast_internet", value=bool(on))
        self.use_internet = bool(on)
        self._retry_at = None
        await self._store.async_save(self._data())
        self.entry.async_create_background_task(self.hass, self._async_tick(), "price forecast refresh")
        self._notify()

    async def async_set_plan(self, on: bool) -> None:
        from .i18n import msg

        if bool(on) != self.use_in_plan:
            q = self.quality.summary()
            self._log("price_setting", msg("pf_set_plan_on" if on else "pf_set_plan_off"),
                      key="price_forecast_plan", value=bool(on), ok=q["ok"], days=q["days"])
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
            # Spot prices of yesterday … tomorrow every 3 h: pairs with the own tariff price right away
            # (tariff relation). A failure is logged but does not stop the training.
            if self._spot_at is None or now - self._spot_at >= WEATHER_EVERY:
                today = dt_util.utcnow().date()
                try:
                    self._add_spot(await self._async_spot(today - timedelta(days=1), today + timedelta(days=1)))
                    self._spot_at = now
                except Exception as err:  # noqa: BLE001
                    _LOGGER.info("Price forecast: recent spot prices not available (%s)", err)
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

    async def _async_spot(self, start: date, end: date) -> dict[str, float]:
        """Spot prices of the days start … end: Energy-Charts, else SMARD (raises a named step error)."""
        s_unix = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp())
        e_unix = int(datetime(end.year, end.month, end.day, 23, 59, tzinfo=timezone.utc).timestamp())
        spot, first_err = {}, None
        try:
            answer = await self._get_json(URL_SPOT, {"bzn": "DE-LU", "start": s_unix, "end": e_unix},
                                          timeout=TIMEOUT_SPOT_S)
            spot = parse_spot(answer)
            if not spot:
                raise RuntimeError("no prices in the answer")
            self.spot_license, self.spot_source = spot_license(answer) or self.spot_license, "energy-charts"
        except Exception as err:  # noqa: BLE001 - try SMARD next
            first_err = err
        if not spot:
            try:
                spot = await self._async_smard(s_unix, e_unix)
                switched = self.spot_source != "smard"
                self.spot_license, self.spot_source = SMARD_LICENSE, "smard"
            except Exception as err:  # noqa: BLE001
                a = f"{type(first_err).__name__}: {first_err}" if str(first_err) else type(first_err).__name__
                b = f"{type(err).__name__}: {err}" if str(err) else type(err).__name__
                raise _Step("spot_prices", None, f"Energy-Charts {a}; SMARD {b}") from err
            from .i18n import msg

            if switched:        # log the change of source once, not for every portion
                self._log("price_spot_fallback", msg("pf_spot_fallback", error=_short(first_err)),
                          error=_short(first_err), spot_source="smard", start=start.isoformat(), end=end.isoformat())
        return spot

    def _add_spot(self, spot: dict[str, float]) -> None:
        """Keep recent spot prices and learn the tariff relation from hours with an own price."""
        cut = (dt_util.utcnow() - timedelta(days=30)).isoformat()
        self.spot = {**{k: v for k, v in self.spot.items() if k >= cut}, **spot}
        for key, ct in spot.items():
            if key in self.history:
                self.tmap.add(datetime.fromisoformat(key), ct, self.history[key])

    async def _async_train(self, start: date, end: date) -> None:
        """Spot prices and the weather forecasts of those days → KNN samples (raises with the step name set)."""
        spot = await self._async_spot(start, end)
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
        self._add_spot(spot)
        self.trained_until = end.isoformat()
        _LOGGER.info("Price forecast: %s hours learned (%s – %s)", added, start, end)
        from .i18n import msg

        self._log("price_trained", msg("pf_trained", start=start.isoformat(), end=end.isoformat(), n=added,
                                       d=self.knn.days),
                  start=start.isoformat(), end=end.isoformat(), hours=added, trained_days=self.knn.days,
                  tariff_pairs=len(self.tmap.pairs), spot_source=self.spot_source)

    # ---------------------------------------------------------------- forecast
    def _compute(self, known_end: Optional[datetime]) -> None:
        now = dt_util.utcnow()
        start = _hour(known_end.astimezone(timezone.utc)) if known_end else _hour(now) + timedelta(hours=1)
        stop = _hour(now) + timedelta(hours=HORIZON_H)
        today = dt_util.now().date()
        pts = []
        hist = self._local_history()
        # Level correction: the model's estimate of the last known hours against the real own prices.
        pairs = []
        t = start - timedelta(hours=LEVEL_HOURS)
        while t < start:
            key = t.isoformat()
            real = self.history.get(key)
            # Neighbours only from days before the checked hour's day (like an estimate made in advance).
            day0 = t.replace(hour=0).isoformat()
            m = model_estimate(dt_util.as_local(t), self.knn, self.tmap, self.weather.get(key), before=day0) \
                if real is not None else None
            if m is not None:
                pairs.append((m[1], real))
            t += timedelta(hours=1)
        self.level_offset, self.level_hours = level_offset(pairs)
        t = start
        while t < stop:
            key = t.isoformat()
            local = dt_util.as_local(t)
            e = estimate(local, today, hist, self.knn, self.tmap, self.weather.get(key), self.level_offset)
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
            await self._async_backtest()
            await self.hass.async_add_executor_job(self._compute, known_end)
            self._log_changes()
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
        q = self.quality.summary()
        if not self.use_in_plan or known_end is None or not q["ok"]:
            return []
        # Approved by the backtest: only estimates of the weather model (the backtest checked only those).
        pts = [p for p in self.points if p[0] >= known_end and (q.get("basis") != "backtest" or p[4] == "model")]
        from .gridcharge_plan import PriceSlot

        return [PriceSlot(p[0], p[0] + timedelta(hours=1), p[1]) for p in pts]

    def display_est_slots(self, known_end: Optional[datetime]) -> list[Any]:
        """Cautious estimated prices (P10, hourly) after the known prices, for the chart only.

        Unlike ``plan_est_slots`` they come without the switch and the quality gate: the plan uses
        them only to draw the "pays off up to" line, never to decide.
        """
        if known_end is None:
            return []
        from .gridcharge_plan import PriceSlot

        return [PriceSlot(p[0], p[0] + timedelta(hours=1), p[1]) for p in self.points if p[0] >= known_end]

    def plan_end_value(self, known_end: Optional[datetime]) -> Optional[float]:
        """Cautious mean value of the first 12 h after the known prices (shown in the card)."""
        return end_value(self.points, known_end) if known_end is not None else None

    async def _async_smard(self, s_unix: int, e_unix: int) -> dict[str, float]:
        """Spot prices from SMARD: the weekly files that overlap the period (hour, else quarter hour)."""
        last_err: Optional[Exception] = None
        for res in ("hour", "quarterhour"):
            try:
                index = await self._get_json(f"{URL_SMARD}index_{res}.json", {}, timeout=TIMEOUT_SPOT_S)
                raw = index.get("timestamps", []) if isinstance(index, dict) else []
                stamps = sorted(int(x) for x in raw if isinstance(x, (int, float)))
                week = 7 * 24 * 3600 * 1000
                want = [t for t in stamps if t <= e_unix * 1000 and t + week > s_unix * 1000]
                if not want:
                    raise RuntimeError("no weekly file for the period")
                out: dict[str, float] = {}
                for t in want[:4]:
                    out.update(parse_smard(await self._get_json(f"{URL_SMARD}4169_DE-LU_{res}_{t}.json", {},
                                                                timeout=TIMEOUT_SPOT_S)))
                lo = datetime.fromtimestamp(s_unix, tz=timezone.utc).isoformat()
                hi = datetime.fromtimestamp(e_unix, tz=timezone.utc).isoformat()
                out = {k: v for k, v in out.items() if lo <= k <= hi}
                if out:
                    return out
                raise RuntimeError("no prices in the answer")
            except Exception as err:  # noqa: BLE001 - try the other resolution
                last_err = err
        raise last_err or RuntimeError("SMARD not available")

    def attribution(self) -> str:
        """Data credit: the spot source with its licence, and Open-Meteo."""
        credit = "SMARD.de" if self.spot_source == "smard" else SPOT_CREDIT
        spot = f"{credit}: {self.spot_license}" if self.spot_license else credit
        return f"{spot} · {WEATHER_CREDIT}"

    def attributes(self) -> dict[str, Any]:
        q = self.quality.summary()
        return {
            "ampere_price_forecast": True,
            "points": [[p[0].isoformat(), p[1], p[2], p[3], p[4]] for p in self.points],
            "source": self.source(), "use_internet": self.use_internet, "use_in_plan": self.use_in_plan,
            "internet_ok": self.internet_ok, "last_error": self.last_error,
            "quality_days": q["days"], "mae_ct": q["mae"], "mae_base_ct": q["mae_base"], "quality_ok": q["ok"],
            "level_offset_ct": self.level_offset, "level_hours": self.level_hours,
            "quality_basis": q["basis"], "quality_veto": q["veto"], "backtest_days": q["bt_days"],
            "backtest_mae_ct": q["bt_mae"], "backtest_mae_base_ct": q["bt_mae_base"], "backtest_ok": q["bt_ok"],
            "trained_days": self.knn.days, "tariff_relation": [round(x, 3) for x in self.tmap.coef()],
            "tariff_pairs": len(self.tmap.pairs), "own_price_days": len({k[:10] for k in self.history}),
            "attribution": self.attribution(),
            "spot_license": self.spot_license, "spot_source": self.spot_source, "weather_link": WEATHER_LINK,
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
