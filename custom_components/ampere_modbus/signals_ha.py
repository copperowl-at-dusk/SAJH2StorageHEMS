"""Signal archive in Home Assistant: records actual values, forecasts and states every quarter hour.

Once a minute the live flows are sampled; at the start of each quarter hour the means of the
past quarter are stored, together with the states of the controllers and – per lead time
(24 h, 6 h, 1 h) – what the forecasts say now for the quarter that lies that far ahead.
The signal card reads the archive with the WebSocket command ``ampere_modbus/signal_series``
(read only, at most 31 days per request).  On first start the actual values are filled in
once from the Home Assistant statistics (5-minute values of the last days, hourly before).
Forecasts of the past cannot be filled in: they exist from the first start on.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional

from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .flows import signed_flows
from .signals import (DAY_TYPES, KEEP_DAYS, LEADS, MAX_SPAN, PLAN_STATES, Accumulator, SignalArchive, code,
                      lead_targets, quarter_start)

_LOGGER = logging.getLogger(__name__)

SAMPLE = timedelta(minutes=1)
SAVE_DELAY = 900                     # seconds; the archive is a few MB, saved at most every 15 min
STORE_VERSION = 1
# Signals with one decimal place (states, percent); everything else three.
DIGITS = {"soc": 1, "price": 2, "level_ct": 2, "auto_target": 1, "reserve": 1, "grid_share": 1, "caution": 2}

# Groups and signals for the card (names are the archive keys; @lead is added for forecasts).
GROUPS = {
    "solar": {"actual": ["pv"], "forecast": ["pv"], "band": "pv", "states": ["st_nn"]},
    "house": {"actual": ["house"], "forecast": ["house"], "states": ["st_absent", "day_type"]},
    "price": {"actual": ["price"], "forecast": ["price"], "band": "price", "states": ["st_price_ok", "st_price_plan", "level_ct"]},
    "storage": {"actual": ["soc", "battery", "grid"], "forecast": ["soc", "charge"],
                "states": ["plan_state", "auto_target", "reserve", "caution"]},
    "shift": {"actual": ["grid_share"], "forecast": [], "states": ["st_shift", "day_type"]},
}


class SignalRecorder:
    """Records the signals of one config entry."""

    def __init__(self, hass, entry, hub) -> None:
        self.hass = hass
        self.entry = entry
        self.hub = hub
        self.archive = SignalArchive()
        self.acc = Accumulator()
        self.backfilled = False
        self._store = Store(hass, STORE_VERSION, f"{DOMAIN}.signals.{entry.entry_id}")
        self._unsub = None
        self._listeners: list[Callable[[], None]] = []

    # ---------------------------------------------------------------- setup
    async def async_setup(self) -> None:
        try:
            d = await self._store.async_load() or {}
            self.archive = SignalArchive.from_dict(d.get("archive"))
            self.backfilled = bool(d.get("backfilled"))
        except Exception:  # noqa: BLE001 - a broken store starts empty
            _LOGGER.warning("Signal archive unreadable, starting empty", exc_info=True)
        self._unsub = async_track_time_interval(self.hass, self._tick, SAMPLE)
        if not self.backfilled:
            # After the other controllers and the recorder have started.
            self.hass.loop.call_later(120, lambda: self.hass.async_create_task(self.async_backfill()))

    async def async_unload(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None
        await self._store.async_save(self._data())

    def _data(self) -> dict[str, Any]:
        return {"archive": self.archive.as_dict(), "backfilled": self.backfilled}

    def _save(self) -> None:
        self._store.async_delay_save(self._data, SAVE_DELAY)

    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb) if cb in self._listeners else None

    def _ctl(self, name: str):
        return self.hass.data.get(DOMAIN, {}).get(self.entry.entry_id, {}).get(name)

    # ---------------------------------------------------------------- live
    def _live(self) -> dict[str, Optional[float]]:
        """Actual values now: flows in kW (+ battery charging, + grid import), state of charge in %."""
        d = self.hub.data or {}
        f = signed_flows(d)
        kw = lambda w: None if w is None else w / 1000.0  # noqa: E731
        soc = None
        for k in ("battery_1_soc", "bms_bat1_soc", "batterylevel"):
            v = d.get(k)
            if isinstance(v, (int, float)):
                soc = float(v)
                break
        return {"pv": kw(f.get("pv")), "house": kw(f.get("house")), "battery": kw(f.get("battery")),
                "grid": kw(f.get("grid")), "soc": soc}

    def _states(self, now: datetime) -> dict[str, Optional[float]]:
        """States of the controllers at the end of a quarter hour."""
        out: dict[str, Optional[float]] = {}
        gc = self._ctl("gridcharge")
        if gc is not None:
            r = gc.result
            out["price"] = _price_at(gc, now - timedelta(minutes=1))
            out["plan_state"] = code(getattr(r, "status", None), PLAN_STATES) if r else None
            out["auto_target"] = gc.auto_target if gc._auto_on() else None
            out["reserve"] = getattr(gc, "_reserve_level", None)
            out["caution"] = gc.caution()
        solar = self._ctl("solar")
        if solar is not None:
            out["st_nn"] = 1.0 if solar.nn_active else 0.0
        prices = self._ctl("prices")
        if prices is not None:
            q = prices.quality.summary()
            out["st_price_ok"] = 1.0 if q.get("ok") else 0.0
            out["st_price_plan"] = 1.0 if (prices.use_in_plan and q.get("ok")) else 0.0
            out["level_ct"] = prices.level_offset if prices.level_hours else None
        balance = self._ctl("balance")
        if balance is not None:
            absent = balance.absent_now()
            out["st_absent"] = None if absent is None else (1.0 if absent else 0.0)
            out["day_type"] = code((balance.info or {}).get("type"), DAY_TYPES)
        shift = self._ctl("shift")
        if shift is not None:
            s = shift.settings
            out["st_shift"] = 1.0 if (s.get("mode") == "auto" and s.get("active")) else 0.0
        shadow = self._ctl("shadow")
        if shadow is not None:
            share = getattr(getattr(shadow, "view", None), "grid_share", None)
            out["grid_share"] = share * 100.0 if share is not None else None
        return out

    def _forecasts(self, target: datetime) -> dict[str, Optional[float]]:
        """What the forecasts say now for the quarter hour starting at ``target`` (UTC)."""
        out: dict[str, Optional[float]] = {}
        local = target.astimezone(dt_util.DEFAULT_TIME_ZONE)
        solar = self._ctl("solar")
        if solar is not None and solar.has_data():
            from .solar_geo import floor_quarter
            from .solar_learn import key

            m = solar.meta.get(key(floor_quarter(target)))
            if m:
                out["pv"], out["pv_p10"], out["pv_p90"] = (m["p50"] * 4.0, m["p10"] * 4.0, m["p90"] * 4.0)
        balance = self._ctl("balance")
        prof = getattr(balance, "profile", None) if balance is not None else None
        if prof is not None and prof.load:
            absent, factor = balance.load_at(local)
            load = (prof.absent_load or prof.load) if absent else prof.load
            out["house"] = load[local.hour] * max(0.0, factor)
        gc = self._ctl("gridcharge")
        if gc is not None:
            known = _price_at(gc, target)
            if known is not None:
                out["price"] = known
            else:
                prices = self._ctl("prices")
                for p in (prices.points if prices is not None else []):
                    if p[0] <= target < p[0] + timedelta(hours=1):
                        out["price"], out["price_p10"], out["price_p90"] = p[2], p[1], p[3]
                        break
            r = gc.result
            if r is not None:
                soc = None
                for t, v in r.soc_forecast or []:
                    if t.astimezone(timezone.utc) <= target:
                        soc = v
                    else:
                        break
                out["soc"] = soc
                if r.soc_forecast:
                    kw = 0.0
                    for slot in r.selected or []:
                        if slot.start <= target < slot.end:
                            kw = (r.slot_kw or {}).get(slot.start, getattr(gc, "settings", {}).get("charge_kw", 0.0))
                            break
                    out["charge"] = kw
        return out

    def _tick(self, _now: Any = None) -> None:
        try:
            now = dt_util.utcnow()
            done = self.acc.add(now, self._live())
            if done is None:
                return
            quarter, means = done
            for name, v in means.items():
                self.archive.put(name, quarter, v, DIGITS.get(name, 3))
            for name, v in self._states(now).items():
                self.archive.put(name, quarter, v, DIGITS.get(name, 3))
            for lead, target in lead_targets(now).items():
                for name, v in self._forecasts(target).items():
                    if name.endswith(("_p10", "_p90")) and lead != "24h":
                        continue
                    self.archive.put(f"{name}@{lead}", target, v, DIGITS.get(name.split("_")[0], 3))
            if quarter.hour == 0 and quarter.minute == 0:
                self.archive.trim(now.date())
            self._save()
            for cb in list(self._listeners):
                cb()
        except Exception:  # noqa: BLE001 - recording must never disturb control
            _LOGGER.debug("Signal recording failed", exc_info=True)

    # ---------------------------------------------------------------- backfill
    async def async_backfill(self) -> None:
        """Fill in actual values from the HA statistics once (live values are never overwritten)."""
        try:
            from homeassistant.components.recorder import get_instance
            from homeassistant.components.recorder.statistics import statistics_during_period
        except ImportError:
            return
        reg = er.async_get(self.hass)
        eid = lambda u: reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_{self.entry.entry_id}_{u}")  # noqa: E731
        ids = {"pv": eid("flow_pv"), "house": eid("flow_house"), "battery": eid("flow_battery"),
               "grid": eid("flow_grid"), "soc": eid("battery_1_soc") or eid("batterypercent")}
        ids = {k: v for k, v in ids.items() if v}
        now = dt_util.utcnow()
        filled = 0
        try:
            for period, start, step in (("hour", now - timedelta(days=KEEP_DAYS), timedelta(hours=1)),
                                        ("5minute", now - timedelta(days=10), timedelta(minutes=5))):
                stats = await get_instance(self.hass).async_add_executor_job(
                    statistics_during_period, self.hass, start, now, set(ids.values()), period, None, {"mean"})
                for name, entity in ids.items():
                    scale = 1.0 if name == "soc" else 0.001
                    # 5-minute values: mean of the three in a quarter hour (hourly: one value for four quarters).
                    bucket: dict[datetime, list[float]] = {}
                    for row in stats.get(entity, []):
                        mean = row.get("mean")
                        begin = row.get("start")
                        if mean is None or begin is None:
                            continue
                        t0 = datetime.fromtimestamp(begin, tz=timezone.utc) if isinstance(begin, (int, float)) else begin
                        if period == "hour":
                            for i in range(4):
                                self.archive.put(name, t0 + timedelta(minutes=15 * i), mean * scale,
                                                 DIGITS.get(name, 3), keep=period == "hour")
                                filled += 1
                        else:
                            bucket.setdefault(quarter_start(t0), []).append(mean * scale)
                    for q, vals in bucket.items():
                        self.archive.put(name, q, sum(vals) / len(vals), DIGITS.get(name, 3))
                        filled += 1
            prices = self._ctl("prices")
            for iso, ct in (prices.history.items() if prices is not None else []):
                t0 = dt_util.parse_datetime(iso)
                if t0 is not None and t0 >= now - timedelta(days=KEEP_DAYS):
                    for i in range(4):
                        self.archive.put("price", t0 + timedelta(minutes=15 * i), ct, 2, keep=True)
        except Exception:  # noqa: BLE001 - without statistics the archive starts with live values
            _LOGGER.info("Signal archive: statistics could not be read", exc_info=True)
            return
        self.backfilled = True
        self._save()
        _LOGGER.info("Signal archive: %d quarter values filled in from the statistics", filled)

    # ---------------------------------------------------------------- query
    def query(self, start: datetime, end: datetime) -> dict[str, Any]:
        names = self.archive.names()
        return {"series": self.archive.series(names, start, end), "oldest": self.archive.oldest(),
                "keep_days": KEEP_DAYS, "leads": list(LEADS), "groups": GROUPS,
                "plan_states": PLAN_STATES, "day_types": DAY_TYPES, "now": int(dt_util.utcnow().timestamp() * 1000),
                "horizon_h": self.horizon_hours()}

    def horizon_hours(self) -> float:
        """Furthest forecast ahead (hours), for the right end of the card's time window."""
        now = dt_util.utcnow()
        ends = []
        prices = self._ctl("prices")
        if prices is not None and prices.points:
            ends.append(prices.points[-1][0] + timedelta(hours=1))
        gc = self._ctl("gridcharge")
        if gc is not None and gc.slots:
            ends.append(max(x.end for x in gc.slots))
        solar = self._ctl("solar")
        if solar is not None and getattr(solar, "meta", None):
            from .solar_learn import from_key

            ends.append(from_key(max(solar.meta)) + timedelta(minutes=15))
        return round(max(((e - now).total_seconds() / 3600.0 for e in ends), default=24.0), 1)

    def future(self) -> dict[str, list]:
        """The current forecasts from now to the horizon (not archived yet), per signal, for the card."""
        out: dict[str, list] = {}
        t = quarter_start(dt_util.utcnow())
        end = t + timedelta(hours=self.horizon_hours())
        while t < end:
            ms = int(t.timestamp() * 1000)
            for name, v in self._forecasts(t).items():
                if v is not None:
                    out.setdefault(name, []).append([ms, round(v, DIGITS.get(name.split("_")[0], 3))])
            t += timedelta(minutes=15)
        return out


def _price_at(gc, t: datetime) -> Optional[float]:
    """Known tariff price of the interval containing ``t`` (ct/kWh), None if unknown."""
    for slot in gc.slots or []:
        if slot.start <= t < slot.end:
            return slot.price
    return None


def async_register_ws(hass) -> None:
    """WebSocket command for the signal card (read only)."""
    from homeassistant.components import websocket_api
    from homeassistant.core import callback
    import voluptuous as vol

    if hass.data.get(f"{DOMAIN}_signals_ws"):
        return
    hass.data[f"{DOMAIN}_signals_ws"] = True

    @websocket_api.websocket_command({
        vol.Required("type"): f"{DOMAIN}/signal_series",
        vol.Required("entity_id"): str,
        vol.Required("start"): str,
        vol.Required("end"): str,
        vol.Optional("future", default=False): bool,
    })
    @callback
    def ws_series(hass, connection, msg) -> None:
        ent = er.async_get(hass).async_get(msg["entity_id"])
        rec = (hass.data.get(DOMAIN, {}).get(ent.config_entry_id) or {}).get("signals") if ent else None
        start, end = dt_util.parse_datetime(msg["start"]), dt_util.parse_datetime(msg["end"])
        if rec is None or start is None or end is None or end <= start or end - start > MAX_SPAN:
            connection.send_error(msg["id"], "invalid", "unknown signal sensor or invalid period")
            return
        result = rec.query(start, end)
        if msg.get("future"):
            result["future"] = rec.future()
        connection.send_result(msg["id"], result)

    websocket_api.async_register_command(hass, ws_series)


from homeassistant.components.sensor import SensorEntity  # noqa: E402


class SignalArchiveSensor(SensorEntity):
    """State: days in the signal archive; the marker lets the signal card find it."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "signal_archive"
    _attr_icon = "mdi:chart-timeline-variant-shimmer"
    _attr_native_unit_of_measurement = "d"

    def __init__(self, rec: SignalRecorder, entry_id: str, device_info) -> None:
        self.rec = rec
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_signal_archive"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.rec.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> int:
        return len(self.rec.archive.days)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"ampere_signals": True, "oldest_day": self.rec.archive.oldest(), "keep_days": KEEP_DAYS,
                "signals": len(self.rec.archive.names()), "backfilled": self.rec.backfilled}
