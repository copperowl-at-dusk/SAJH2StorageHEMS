"""Grid charging: fetch prices, compute the plan and – only if allowed – apply it.

Prices: action ``tibber.get_prices`` of the Home Assistant Tibber integration
(total price incl. taxes in €/kWh, hours or quarter hours).

On the inverter (only with the switch "Grid charging control" and writing
allowed in the options):
- charge slot 7 (0x3618–0x361A) = the running block (hh:mm), today's weekday
  only, power in % of the rated power
- enable bit 6 in 0x3604, self-consumption outside the slots (0x365F = 1),
  app mode time-of-use (0x3647 = 1)
- after the block or when the target is reached: clear bit 6 and restore the
  app mode and 0x365F to the values read before.

0x3604, 0x3647 and 0x365F are read fresh before every change.  If Home
Assistant fails in the middle of a block, the slot ends at the written time and
is valid today only; afterwards the inverter keeps running time-of-use with
self-consumption outside the slots (which behaves like self-consumption).  The
values are restored when Home Assistant stops.
"""

from __future__ import annotations

import asyncio
import math
import time

import logging
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BATTERY_NOMINAL_CAPACITY_KWH,
    CONF_INVERTER_NOMINAL_POWER_KW,
    CONF_PV_FORECAST_ENTITY,
    CONF_TIBBER_HOME,
    DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
    DEFAULT_INVERTER_NOMINAL_POWER_KW,
    DOMAIN,
)
from .activity import SRC_GRID, activity_for
from .gridcharge_plan import PlanInput, PlanResult, auto_target, auto_target_why, merge_blocks_kw, plan, target_why_parts, slots_from_entries, write_window
from .flows import signed_flows
from .i18n import fnum, language_of, msg, render, render_all, t, tagged
from .misload import CAUTION_MAX, Tracker

_LOGGER = logging.getLogger(__name__)

SLOT = 7                      # own charge slot; slots 1–6 stay untouched
SLOT_BIT = 1 << (SLOT - 1)    # enable bit of the slot in 0x3604
TICK = timedelta(seconds=60)  # planning interval
PRICE_REFRESH = timedelta(minutes=15)  # fetch prices this often
MIN_SHAPE_SHARE = 0.2     # shaped charging power never below 20 % of the rated power
PCT_HYSTERESIS = 10       # rewrite the running window only for a power change of ≥ 10 points
ERROR_PAUSE = timedelta(minutes=5)     # wait after a write error (doubles with each further error)
ERROR_PAUSE_MAX = timedelta(hours=2)   # longest wait between attempts after errors
PRICE_TIMEOUT = 30          # s for tibber.get_prices
CLOCK_TOLERANCE = timedelta(minutes=3)  # max. inverter clock deviation
PRICE_RETRY = timedelta(minutes=1)     # retry after a price error
PROBLEM_DELAY = timedelta(minutes=3)   # a problem is logged once it lasts this long
NOT_PROBLEMS = {"gc_import_limited"}    # hints shown in the card, not logged as problems
REENGAGE_SOC = 3.0            # % – hysteresis against on/off at the target
RESTORABLE_MODES = (0, 1, 2)      # app modes we can restore safely (the battery never feeds the grid)
FRESH_KEYS = ["charge_slot_enable", "app_mode", "tou_outside_mode"]  # read before each change

SETTINGS_DEFAULTS: dict[str, Any] = {
    "mode": "off",          # off | limit | auto
    "active": False,        # False = plan only, write nothing
    "price_limit": 22.0,    # ct/kWh
    "target_soc": 80.0,     # %
    "charge_kw": 3.0,
    "min_spread": 5.0,      # ct/kWh
    "efficiency": 90.0,     # %
    "pv_credit": 50.0,      # %
    "price_offset": 0.0,    # ct/kWh surcharge on the Tibber price
    "predictive": False,    # forecast the state of charge from the learned consumption
    "pred_margin": 10.0,    # %, safety margin on the learned consumption
    "reserve_charge": True,  # fill a raised reserve (0x3644) from the grid
    "reserve_hours": 12.0,   # h after raising the reserve until it should be reached
    "reserve_max_price": 0.0,  # ct/kWh, 0 = no cap for reserve charging
    "hold": True,           # predictive: hold the charge in cheap intervals if it pays off
    "target_auto": False,   # predictive: target = lowest state of charge that covers the forecast (target_soc = maximum)
    "adapt_caution": True,  # learn from mis-charged and short days: margin and PV quantile (see misload.py)
    "shape_power": True,    # power per interval: full power in the cheapest, shared power in equally priced ones
    "feedin_price": 0.0,    # ct/kWh feed-in tariff; > 0: the automatic target is the cheapest (cost criterion)
}
BOOL_SETTINGS = ("active", "predictive", "reserve_charge", "hold", "target_auto", "adapt_caution", "shape_power")
AUTO_TARGET_EVERY = timedelta(minutes=15)   # the automatic target is searched again at most this often
SETTINGS_LIMITS: dict[str, tuple[float, float]] = {
    "price_limit": (-20.0, 100.0),
    "target_soc": (10.0, 100.0),
    "charge_kw": (0.5, 20.0),
    "min_spread": (0.0, 30.0),
    "efficiency": (60.0, 100.0),
    "pv_credit": (0.0, 100.0),
    "price_offset": (-20.0, 40.0),
    "pred_margin": (0.0, 50.0),
    "reserve_hours": (1.0, 48.0),
    "reserve_max_price": (0.0, 100.0),
    "feedin_price": (0.0, 50.0),
}
HOLD_PCT = 1                  # % – power of a holding window: the house runs on the grid, the battery keeps its charge


# Release reasons (internal log texts) → codes for the activity log.
RELEASE_CODES = {"no charge block active": "plan", "error while setting": "error", "override": "override",
                 "control off": "off", "Home Assistant stopping": "stop", "integration unloading": "unload"}



class _Refused(RuntimeError):
    """A change refused on purpose; ``part`` is the language-neutral reason."""

    def __init__(self, part: list) -> None:
        """Keep the reason part; the English text is the exception message."""
        self.part = part
        super().__init__(render("en", part))


POWER_PLAN_EVERY = timedelta(minutes=15)   # power-only changes of the plan are logged at most this often


def _num(v: Any) -> Optional[float]:
    """Float or None for missing and non-numeric values."""
    try:
        return None if v in (None, "", "unknown", "unavailable") else float(v)
    except (TypeError, ValueError):
        return None


class GridChargeController:
    """Plans grid charging every minute and applies it if allowed."""

    def __init__(self, hass: HomeAssistant, entry, hub, forecast=None) -> None:
        """Keep references; nothing is read or written until async_setup."""
        self.hass = hass
        self.forecast = forecast
        self.entry = entry
        self.hub = hub
        self.settings: dict[str, Any] = dict(SETTINGS_DEFAULTS)
        self.auto_target: Optional[float] = None   # automatic target state of charge (predictive)
        self._store = Store(hass, 1, f"{DOMAIN}.gridcharge.{entry.entry_id}")
        self._saved: Optional[dict[str, int]] = None   # values before our change
        self._applied: Optional[tuple[str, str, int]] = None   # written window (start, end, %)
        self._applied_until: Optional[datetime] = None
        self._written: dict[str, int] = {}      # what we wrote, to detect other writers
        self._pending = False
        self._stop_unsub: Optional[CALLBACK_TYPE] = None
        self._entries: list[dict[str, Any]] = []
        self._prices_at: Optional[datetime] = None
        # Problems are kept as language-neutral message parts (see i18n.msg).
        self._price_error: Optional[list] = None
        self._control_error: Optional[list] = None
        self._pause_until: Optional[datetime] = None
        self._error_count = 0               # write errors in a row (backoff)
        self._op_lock = asyncio.Lock()      # one tick, release or unload at a time
        self._unloading = False
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._busy = False
        self.price_home = None
        self.result: PlanResult = plan(PlanInput(now=dt_util.now(), slots=[]))
        self.slots = []
        self._logged_problem: Optional[str] = None   # last problem written to the activity log
        self._overridden = False                       # another system took over (until released)
        self._applied_kind: Optional[str] = None       # "price", "reserve" or "hold" for the written window
        # Reserve charging: last seen reserve (0x3644) and when it was raised.
        self._reserve_level: Optional[float] = None
        self._reserve_since: Optional[datetime] = None
        # Mis-charging and the learned caution; the automatic target with its reason and run time.
        self.misload = Tracker()
        self.auto_target_reason: Optional[dict[str, Any]] = None
        self._auto_at: Optional[datetime] = None
        self._auto_key: Optional[tuple] = None
        self.auto_target_ms: Optional[float] = None

    # ---------------------------------------------------------- reserve charging
    def _reserve_mark(self) -> dict[str, Any]:
        """Stored form of the reserve mark."""
        return {"level": self._reserve_level,
                "since": self._reserve_since.isoformat() if self._reserve_since else None}

    def _load_reserve_mark(self, data: Any) -> None:
        """Reserve mark from the store (ignored if damaged)."""
        try:
            level = data.get("level") if isinstance(data, dict) else None
            since = data.get("since") if isinstance(data, dict) else None
            self._reserve_level = float(level) if level is not None and math.isfinite(float(level)) else None
            self._reserve_since = dt_util.parse_datetime(since) if since else None
        except (TypeError, ValueError):
            self._reserve_level, self._reserve_since = None, None

    def _reserve_input(self, now: datetime) -> dict[str, Any]:
        """Reserve charging inputs: the reserve (0x3644) and the deadline after its last raise.

        The deadline starts when the reserve goes up; lowering it changes nothing.
        """
        if not self.settings.get("reserve_charge"):
            return {}
        level = _num((self.hub.data or {}).get("ongrid_discharge_depth"))
        if level is None or not 0 <= level <= 100:
            return {}
        first = self._reserve_level is None
        if not first and level > self._reserve_level + 0.5:
            # Raised: the deadline starts now.
            self._reserve_since = now
        if self._reserve_level != level:
            self._reserve_level = level
            self.hass.async_create_task(self._async_save())
        # First sighting (new install or update): the current reserve was not "just raised".
        if self._reserve_since is None:
            return {}
        deadline = self._reserve_since + timedelta(hours=float(self.settings["reserve_hours"]))
        return {"reserve_soc": level, "reserve_deadline": deadline,
                "reserve_max_price": float(self.settings["reserve_max_price"]),
                "reserve_active": self._applied_kind == "reserve"}

    # ---------------------------------------------------------- activity log
    def _log(self, kind: str, *parts: Any, **data: Any) -> None:
        """Record a decision in the activity log (no-op if the log is missing)."""
        try:
            log = activity_for(self.hass, self.entry.entry_id)
            if log is not None:
                log.add(SRC_GRID, kind, *parts, **data)
        except Exception:  # the log must never break a control step
            _LOGGER.debug("Activity event could not be recorded", exc_info=True)

    def _plan_data(self) -> dict[str, Any]:
        """Numbers of the current plan that explain a decision."""
        r = self.result
        return {"need_kwh": round(r.need_kwh, 2), "grid_kwh": round(r.grid_kwh, 2),
                "price": r.current_price, "avg_price": r.avg_price, "threshold": r.threshold,
                "mode": self.settings["mode"], "target_soc": self.target_effective(), "soc": self._soc()}

    def _power_plan(self, now: Optional[datetime] = None) -> list[list]:
        """Planned charging blocks with their power: [[start, end, kW, kWh, ct/kWh], ...].

        One row per block of equal power (start and end local HH:MM), energy drawn from the
        grid and the average price of its intervals. Blocks that have ended are left out.
        """
        r = self.result
        if r is None or not r.selected:
            return []
        rows = []
        for a, b, kw in merge_blocks_kw(r.selected, r.slot_kw or {}):
            if kw is None or (now is not None and b <= now):
                continue
            inside = [x for x in r.selected if a <= x.start < b]
            hours = sum((x.end - x.start).total_seconds() for x in inside) / 3600.0
            price = sum(x.price * (x.end - x.start).total_seconds() for x in inside) / (hours * 3600.0) if hours else None
            rows.append([f"{dt_util.as_local(a):%H:%M}", f"{dt_util.as_local(b):%H:%M}", round(kw, 1),
                         round(kw * hours, 2), round(price, 1) if price is not None else None])
        return rows

    def _log_power_plan(self, now: datetime) -> None:
        """Log the planned power per block when it changes (not when a block just ends).

        Only while *Adapt power* is on: then the power differs per block and explains the plan.
        """
        if not bool(self.settings.get("shape_power", True)) or self.settings["mode"] == "off":
            self._logged_power_plan = None
            return
        rows = self._power_plan(now)
        # Block end and power: the start of the running block moves on with every interval.
        sig = [(r[1], r[2]) for r in rows]
        old = getattr(self, "_logged_power_plan", None)
        if old is not None and (sig == old or (len(sig) < len(old) and sig == old[len(old) - len(sig):])):
            self._logged_power_plan = sig   # only finished blocks fell off the front
            return
        # Only the power moved (same blocks): at most every POWER_PLAN_EVERY, no log storm while replanning.
        at = getattr(self, "_power_plan_at", None)
        if old is not None and [e for e, _ in sig] == [e for e, _ in old] and at is not None \
                and now - at < POWER_PLAN_EVERY:
            return
        self._logged_power_plan, self._power_plan_at = sig, now
        if not rows:
            return
        kw_max = float(self.settings["charge_kw"])
        self._log("power_plan", msg("gc_power_plan", n=len(rows),
                                    kwh=fnum(sum(r[3] for r in rows), 1), max=fnum(kw_max, 1)),
                  power_plan=rows, kw_max=kw_max, kw_min=self.min_charge_kw(),
                  grid_kwh=round(self.result.grid_kwh, 2), shaped=any(r[2] < kw_max - 1e-6 for r in rows))

    def _auto_on(self) -> bool:
        """True while the target is set automatically (needs predictive charging)."""
        return bool(self.settings.get("target_auto") and self.settings.get("predictive") and self.settings["mode"] != "off")

    def target_effective(self) -> float:
        """Target state of charge in use: the automatic one, else the set one."""
        auto = getattr(self, "auto_target", None)
        return float(auto) if auto is not None and self._auto_on() else float(self.settings["target_soc"])

    def caution(self) -> float:
        """Learned caution of predictive charging (1 = as set), only while the adaptation is on."""
        return self.misload.caution if self.settings.get("adapt_caution") else CAUTION_MAX

    def _track_misload(self, now: datetime) -> None:
        """Feed the mis-charge tracker; once a day adjust the caution and log why."""
        d = self.hub.data or {}
        f = signed_flows(d)
        self.misload.sample(now, f.get("battery"), f.get("grid"), self._soc(), _num(d.get("ongrid_discharge_depth")))
        change = self.misload.judge(now.date())
        if change is None:
            return
        self.hass.async_create_task(self._async_save())
        if not self.settings.get("adapt_caution"):
            return
        key = "mis_caution_less" if change["why"] == "mis" else "mis_caution_more"
        self._log("caution", msg(key, m=fnum(change["mis_kwh"], 1), s=fnum(change["spill_kwh"], 1),
                                 e=fnum(change["empty_kwh"], 1), f=fnum(change["frm"], 1), t=fnum(change["to"], 1)),
                  **change)

    def _predictive_input(self) -> dict[str, Any]:
        """Inputs of predictive charging: profile, discharge floor, absence and PV forecast.

        Missing parts are left out; without a profile the planner falls back to
        target charging and says so.
        """
        if not self.settings.get("predictive"):
            return {}
        caution = self.caution()
        # Less caution: a smaller margin on the learned consumption (and PV towards the median, below).
        out: dict[str, Any] = {"predictive": True, "margin": float(self.settings["pred_margin"]) / 100.0 * caution}
        balance = self.hass.data.get(DOMAIN, {}).get(self.entry.entry_id, {}).get("balance")
        if balance is not None:
            out["profile"] = balance.profile
            out["absent"] = bool(balance.absent_now())
            # Absence and higher demand per moment (calendars), so other days do not change today.
            load_at = getattr(balance, "load_at", None)
            if callable(load_at):
                out["load_at"] = load_at
        out["hold"] = bool(self.settings.get("hold"))
        # The battery stops discharging at the on-grid discharge limit (0x3644).
        floor = _num((self.hub.data or {}).get("ongrid_discharge_depth"))
        if floor is not None and 0 <= floor <= 100:
            out["discharge_floor"] = floor
        # PV forecast: the cautious P25 of the own solar forecast, else the forecast interface.
        solar = self.hass.data.get(DOMAIN, {}).get(self.entry.entry_id, {}).get("solar")
        series = self.forecast.get("pv_kw") if self.forecast is not None else None
        if solar is not None and solar.has_data():
            out["pv_at"] = solar.low_at if caution >= CAUTION_MAX else (lambda t, c=caution: solar.blend_at(t, c))
        elif series is not None:
            out["pv_at"] = series.at
        return out

    def _log_problem(self) -> None:
        """Record a control or price problem once it has lasted PROBLEM_DELAY (not every minute).

        The delay keeps short start-up effects out of the log, e.g. the Tibber
        integration being loaded a little later than this one.
        """
        problem = self._control_error or self._price_error
        key = problem[0] if isinstance(problem, list) and problem else None
        if key in NOT_PROBLEMS:
            key = None
        now = dt_util.now()
        if key != getattr(self, "_problem_key", None):
            self._problem_key, self._problem_since = key, now
        if key and key != self._logged_problem and now - self._problem_since >= PROBLEM_DELAY:
            self._log("problem", problem)
            self._logged_problem = key
        if key is None:
            self._logged_problem = None

    # ---------------------------------------------------------- life cycle
    @property
    def lang(self) -> str:
        """Language for messages (follows the Home Assistant system language)."""
        return language_of(self.hass)

    async def async_setup(self) -> None:
        """Load settings, start the tick and restore on stop."""
        stored = await self._store.async_load() or {}
        for k, v in (stored.get("settings") or {}).items():
            if k in self.settings:
                # Stored values are checked again (a damaged or edited store must not bypass the limits).
                if k in SETTINGS_LIMITS:
                    try:
                        fv = float(v)
                    except (TypeError, ValueError):
                        continue
                    if not math.isfinite(fv):
                        continue
                    lo, hi = SETTINGS_LIMITS[k]
                    v = max(lo, min(hi, fv))
                elif k == "mode" and v not in ("off", "limit", "auto"):
                    continue
                elif k in BOOL_SETTINGS:
                    v = bool(v)
                self.settings[k] = v
        self._saved = stored.get("saved")
        self._load_reserve_mark(stored.get("reserve"))
        self.misload = Tracker.from_store(stored.get("misload"))
        self._unsubs.append(async_track_time_interval(self.hass, self._async_tick, TICK))
        self._stop_unsub = self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._async_on_stop)
        self.hass.async_create_task(self._async_tick())

    async def _async_wait_idle(self) -> bool:
        """Wait for a running tick (at most 60 s); True if the operation lock is now held."""
        try:
            await asyncio.wait_for(self._op_lock.acquire(), timeout=60)
            return True
        except asyncio.TimeoutError:
            _LOGGER.warning("Grid charging: running step did not finish within 60 s; restoring anyway")
            return False

    async def _async_on_stop(self, _event: Event) -> None:
        """Home Assistant stops: wait for a running step, then restore the inverter settings."""
        self._stop_unsub = None
        self._unloading = True
        held = await self._async_wait_idle()
        try:
            if self._applied or self._saved:
                await self._async_release("Home Assistant stopping")
        finally:
            if held:
                self._op_lock.release()

    async def async_unload(self) -> None:
        """Integration unloads: stop the tick, wait for a running one, then restore the inverter settings."""
        self._unloading = True
        for u in self._unsubs:
            u()
        self._unsubs.clear()
        if self._stop_unsub:
            self._stop_unsub()
            self._stop_unsub = None
        held = await self._async_wait_idle()
        try:
            if self._applied or self._saved:
                await self._async_release("integration unloading")
        finally:
            if held:
                self._op_lock.release()

    async def _async_save(self) -> None:
        """Persist settings and the values saved before our change."""
        await self._store.async_save({"settings": self.settings, "saved": self._saved,
                                      "reserve": self._reserve_mark(), "misload": self.misload.to_store()})

    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        """Register an entity callback; returns the function that removes it."""
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        """Tell all entities to write their state."""
        for cb in list(self._listeners):
            cb()

    # ---------------------------------------------------------- settings
    @property
    def write_allowed(self) -> bool:
        """True if writing is enabled in the integration options."""
        return bool(getattr(self.hub, "write_enabled", False))

    @property
    def pv_entity(self) -> Optional[str]:
        """PV forecast sensor chosen in the options (or None)."""
        return self.entry.data.get(CONF_PV_FORECAST_ENTITY) or None

    async def async_set(self, key: str, value: Any) -> None:
        """Change one setting from an entity or the card.

        Args:
            key: a key of SETTINGS_DEFAULTS; numbers are clamped to SETTINGS_LIMITS.
            value: the new value (mode: off/limit/auto).

        Raises:
            ValueError: unknown key or mode.
            PermissionError: control switched on while writing is disabled (tagged for translation).
        """
        # Validate and clamp the new value.
        if key not in self.settings:
            raise ValueError(key)
        if key == "mode" and value not in ("off", "limit", "auto"):
            raise ValueError(value)
        if key in SETTINGS_LIMITS:
            lo, hi = SETTINGS_LIMITS[key]
            fv = float(value)
            # NaN passes Home Assistant's range check and would become the maximum.
            if not math.isfinite(fv):
                raise tagged(ValueError, self.lang, "value_not_finite", name=key)
            value = max(lo, min(hi, fv))
        if key in ("predictive", "reserve_charge", "hold", "target_auto", "adapt_caution", "shape_power"):
            value = bool(value)
        if key == "mode" and value == "off":
            # Switching off must take effect at once, also during an error pause.
            self._pause_until = None
            self._error_count = 0
        if key == "active":
            value = bool(value)
            if value and not self.write_allowed:
                raise tagged(PermissionError, self.lang, "write_disabled")
            self._control_error = None
            self._pause_until = None
            self._error_count = 0
        if key == "shape_power" and bool(self.settings.get("shape_power", True)) != value:
            self._log("setting", msg("gc_set_shape_on" if value else "gc_set_shape_off"),
                      key="shape_power", value=value, kw_max=float(self.settings["charge_kw"]),
                      kw_min=self.min_charge_kw())
        self.settings[key] = value
        await self._async_save()
        # A new surcharge changes all prices.
        if key == "price_offset":
            self._rebuild_slots()
        await self._async_tick()

    # ---------------------------------------------------------- prices
    async def _async_refresh_prices(self, now: datetime) -> None:
        """Fetch today's and tomorrow's prices from Tibber (every 15 min)."""
        if self._prices_at and now - self._prices_at < PRICE_REFRESH:
            return
        # on errors, try again after one minute
        self._prices_at = now - PRICE_REFRESH + PRICE_RETRY
        if not self.hass.services.has_service("tibber", "get_prices"):
            self._price_error = msg("gc_no_tibber")
            self._entries = []
            self._rebuild_slots()
            return
        # Ask for today and tomorrow.
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        try:
            # Own time limit: a hanging price call must not hold the controller lock (stop waits for it).
            async with asyncio.timeout(PRICE_TIMEOUT):
                resp = await self.hass.services.async_call(
                    "tibber", "get_prices",
                    {"start": start.strftime("%Y-%m-%d %H:%M:%S"),
                     "end": (start + timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")},
                    blocking=True, return_response=True,
                )
        except TimeoutError:
            self._price_error = msg("gc_tibber_failed", error=f"timeout {PRICE_TIMEOUT} s")
            _LOGGER.debug("tibber.get_prices timed out")
            return
        except Exception as err:  # the price source must never break the integration
            self._price_error = msg("gc_tibber_failed", error=str(err))
            _LOGGER.debug("tibber.get_prices failed", exc_info=True)
            return
        # Pick the configured home, else the first one.
        homes = (resp or {}).get("prices") or {}
        wanted = (self.entry.data.get(CONF_TIBBER_HOME) or "").strip()
        key = wanted if wanted in homes else next(iter(homes), None)
        if key is None:
            self._price_error = msg("gc_tibber_empty")
            return
        if wanted and wanted not in homes:
            self._price_error = msg("gc_tibber_home", wanted=wanted, used=key)
        else:
            self._price_error = None
        self._entries = list(homes[key])
        self.price_home = key
        self._prices_at = now
        self._rebuild_slots()

    def _rebuild_slots(self) -> None:
        """Turn the raw price list into intervals (with the surcharge)."""
        def _parse(text: str) -> datetime:
            """Parse a Tibber timestamp; naive times are local times."""
            d = dt_util.parse_datetime(text)
            if d is None:
                raise ValueError(text)
            return d if d.tzinfo else d.replace(tzinfo=dt_util.get_default_time_zone())

        self.slots = slots_from_entries(self._entries, float(self.settings["price_offset"]), parse=_parse)

    # ---------------------------------------------------------- measurements
    def _soc(self) -> Optional[float]:
        """Battery state of charge in % from the first register that has a value."""
        d = self.hub.data or {}
        for k in ("battery_1_soc", "bms_bat1_soc", "batterylevel"):
            v = _num(d.get(k))
            if v is not None:
                return v
        return None

    def capacity_kwh(self) -> Optional[float]:
        """Battery capacity in kWh from voltage × Ah, else the configured value."""
        d = self.hub.data or {}
        v, ah = _num(d.get("battery_1_voltage")), _num(d.get("battery_capacity_ah"))
        if v and ah:
            return round(v * ah / 1000.0, 1)
        return _num(self.entry.data.get(CONF_BATTERY_NOMINAL_CAPACITY_KWH, DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH))

    def min_charge_kw(self) -> float:
        """Lowest shaped charging power: 20 % of the rated power (below that the inverter works poorly)."""
        return round(max(0.5, MIN_SHAPE_SHARE * self.rated_w() / 1000.0), 2)

    def charge_kw_now(self) -> float:
        """Power of the running charging block (shaped), else the set maximum."""
        kw = getattr(self.result, "current_kw", None) if self.result else None
        return float(kw) if kw else float(self.settings["charge_kw"])

    def rated_w(self) -> float:
        """Inverter rated power in W (register, else configured value)."""
        rated = _num((self.hub.data or {}).get("power_rated"))
        if rated and rated > 500:
            return rated
        kw = _num(self.entry.data.get(CONF_INVERTER_NOMINAL_POWER_KW, DEFAULT_INVERTER_NOMINAL_POWER_KW)) or 6.0
        return kw * 1000.0

    def _learning(self) -> list[dict[str, Any]]:
        """Progress of the consumption profile used by predictive charging (from the daily balance)."""
        balance = self.hass.data.get(DOMAIN, {}).get(self.entry.entry_id, {}).get("balance")
        try:
            return [x for x in balance.learning() if x["id"] in ("load_profile", "pv_profile")] if balance else []
        except Exception:  # noqa: BLE001 - display only
            return []

    def pv_forecast(self) -> Optional[float]:
        """PV energy of the next 24 h: from the outer control loop if available, else from the sensor in the options."""
        if self.forecast is not None:
            kwh = self.forecast.pv_energy_kwh(24.0)
            if kwh is not None:
                return kwh
        if not self.pv_entity:
            return None
        st = self.hass.states.get(self.pv_entity)
        if st is None:
            return None
        v = _num(st.state)
        if v is None:
            return None
        # Accept Wh and kWh.
        unit = (st.attributes.get("unit_of_measurement") or "").lower()
        return v / 1000.0 if unit == "wh" else v

    def clock_offset(self) -> Optional[timedelta]:
        """Deviation of the inverter clock (measured by the hub when it reads 0x4000)."""
        off = (self.hub.data or {}).get("inverter_clock_offset")
        return timedelta(seconds=off) if isinstance(off, (int, float)) else None

    # ---------------------------------------------------------- tick
    async def _async_tick(self, *_: Any) -> None:
        """One step: refresh prices, plan, apply."""
        # A tick during a running tick is repeated afterwards.
        if self._busy:
            self._pending = True
            return
        if self._unloading:
            return
        self._busy = True
        self._pending = False
        try:
            # Ticks, releases and the unload never overlap (an unload waits for a running tick).
            async with self._op_lock:
                if not self._unloading:
                    await self._async_tick_body()
        finally:
            self._busy = False
            self._notify()
        if self._pending:
            self.hass.async_create_task(self._async_tick())

    async def _async_tick_body(self) -> None:
        """Refresh prices, plan and apply (runs under the operation lock)."""
        now = dt_util.now()
        await self._async_refresh_prices(now)
        s = self.settings
        kw = dict(
            now=now, slots=self.slots, mode=s["mode"], soc=self._soc(),
            capacity_kwh=self.capacity_kwh(), target_soc=float(s["target_soc"]),
            charge_kw=float(s["charge_kw"]), price_limit=float(s["price_limit"]),
            shape_power=bool(s.get("shape_power", True)), min_charge_kw=self.min_charge_kw(),
            min_spread=float(s["min_spread"]), efficiency=float(s["efficiency"]) / 100.0,
            pv_forecast_kwh=self.pv_forecast(), pv_credit=float(s["pv_credit"]), lang=self.lang,
            **self._predictive_input(), **self._reserve_input(now),
        )
        try:
            prices = self.hass.data.get(DOMAIN, {}).get(self.entry.entry_id, {}).get("prices")
            known_end = max((x.end for x in self.slots), default=None)
            kw["est_slots"] = prices.plan_est_slots(known_end) if prices is not None else []
            kw["show_est_slots"] = prices.display_est_slots(known_end) if prices is not None else []
        except Exception:  # noqa: BLE001 - the forecast must never break planning
            kw["est_slots"], kw["show_est_slots"] = [], []
        # The forecast simulation takes a few hundred milliseconds: run it off the event loop.
        try:
            self._track_misload(now)
        except Exception:  # measuring must never break a control step
            _LOGGER.debug("Mis-charge tracking failed", exc_info=True)
        if self._auto_on() and kw.get("predictive"):
            prev = self.auto_target
            # The search takes several plan runs: again only every 15 min or when the inputs change.
            soc = kw.get("soc")
            key = (float(s["target_soc"]), float(s["feedin_price"]), round(self.caution(), 2),
                   round(soc / 5) if soc is not None else None, self._prices_at, s["mode"])
            if prev is None or self._auto_key != key or self._auto_at is None or now - self._auto_at >= AUTO_TARGET_EVERY:
                started = time.perf_counter()
                self.auto_target, why = await self.hass.async_add_executor_job(
                    auto_target_why, kw, 5.0, 0.05, float(s["feedin_price"]) or None)
                self.auto_target_ms = round((time.perf_counter() - started) * 1000.0, 1)
                self.auto_target_reason = why
                self._auto_at, self._auto_key = now, key
            else:
                why = self.auto_target_reason or {}
            kw["target_soc"] = self.auto_target
            # Log a change of the automatic target (not every planning run), with the reason behind it.
            if prev is None or abs(self.auto_target - prev) >= 5.0:
                data = {k: v for k, v in why.items() if k not in ("max",)}
                self._log("target_auto", *target_why_parts(why), frm=prev, to=self.auto_target,
                          max=float(s["target_soc"]), soc=kw.get("soc"), capacity_kwh=kw.get("capacity_kwh"),
                          caution=self.caution(), margin_pct=round(float(s["pred_margin"]) * self.caution(), 1),
                          run_ms=self.auto_target_ms, **data)
        else:
            self.auto_target = None
        self.result = await self.hass.async_add_executor_job(plan, PlanInput(**kw))
        await self._async_apply(now)
        try:
            self._log_power_plan(now)
        except Exception:  # the log must never break a control step
            _LOGGER.debug("Power plan could not be recorded", exc_info=True)
        try:
            self._log_problem()
        except Exception:  # the log must never break a control step
            _LOGGER.debug("Activity problem could not be recorded", exc_info=True)

    def _error_pause(self, now: datetime) -> datetime:
        """Next attempt after a write error: 5 min, doubling up to 2 h (no write storm on a lasting error)."""
        self._error_count += 1
        pause = min(ERROR_PAUSE * (2 ** (self._error_count - 1)), ERROR_PAUSE_MAX)
        return now + pause

    def _keep_applied(self, now: datetime) -> bool:
        """Keep the running window until its end (no write storms at interval borders).

        A reserve window ends as soon as the reserve is reached (it would otherwise charge on).
        """
        soc = self._soc()
        kind = self._applied_kind
        if kind == "reserve":
            level = self._reserve_level
            if not self.settings.get("reserve_charge") or (soc is not None and level is not None and soc >= level):
                return False
        elif kind == "hold":
            if not (self.settings.get("hold") and self.settings.get("predictive")):
                return False
        elif soc is not None and soc >= self.target_effective() and not self.result.current_block:
            return False         # a price window ends at the target
        return bool(self._applied and self._applied_until and now < self._applied_until
                    and self.result.status not in ("off", "full", "no_data"))

    async def _async_apply(self, now: datetime) -> None:
        """Bring the inverter in line with the plan."""
        # The window we want: running block, power in % of the rated power.
        enabled = self.settings["active"] and self.settings["mode"] != "off"
        want = None
        kind = None
        if enabled and self.result.current_block:
            start, end = write_window(self.result.current_block, now)
            pct = int(round(min(100.0, max(1.0, self.charge_kw_now() * 1000.0
                                           / self.rated_w() * 100.0))))
            want, kind = (start, end, pct), self.result.block_kind or "price"
            if start == end:      # e.g. daylight saving change: no valid window
                want = None
        elif enabled and self.result.current_hold:
            # Holding = a charge window at minimal power: the house runs on the grid, the battery
            # keeps its charge, and the window ends by itself in the inverter (as a charge window).
            start, end = write_window(self.result.current_hold, now)
            want, kind = (start, end, HOLD_PCT), "hold"
            if start == end:
                want = None

        # While our window is written: watch for other writers, keep the window.
        if self._applied and enabled:
            if self._detect_override():
                return
            if want is None and self._keep_applied(now):
                return

        # Nothing wanted: restore (unless pausing after an error).
        if want is None:
            if (self._applied or self._saved) and not (self._pause_until and now < self._pause_until):
                # The reason shown in the activity log: override, control off or the plan.
                reason = "no charge block active"
                if self._overridden:
                    reason = "override"
                elif not enabled:
                    reason = "control off"
                await self._async_release(reason)
            return
        if not self.write_allowed:
            self._control_error = msg("write_disabled")
            return
        if self._pause_until and now < self._pause_until:
            return
        # Already written (the reason may change, e.g. from reserve to price).
        if want == self._applied:
            self._applied_kind = kind
            return
        # Hysteresis: the same running window with an end moved by at most 15 minutes and
        # nearly the same power (less than 10 points of the rated power apart) stays as it is
        # (forecast and real state of charge never match exactly; no write for every small change).
        same_pct = want[2] == (self._applied[2] if self._applied else None) or (
            self._applied and kind == self._applied_kind and kind != "hold"
            and abs(int(want[2]) - int(self._applied[2])) < PCT_HYSTERESIS)
        if self._applied and want[0] == self._applied[0] and same_pct:
            try:
                to_min = lambda hm: int(hm[:2]) * 60 + int(hm[3:5])  # noqa: E731
                if abs(to_min(want[1]) - to_min(self._applied[1])) <= 15:
                    return
            except (TypeError, ValueError):
                pass
        cap = self.capacity_kwh() or 0
        if (kind == "price" and not self._applied and cap
                and self.result.need_kwh < cap * REENGAGE_SOC / 100.0):
            return               # hysteresis: start again only for a noticeable need
        # The inverter only knows clock times: refuse if its clock is off.
        off = self.clock_offset()
        if off is not None and abs(off) > CLOCK_TOLERANCE:
            self._control_error = msg("gc_clock", minutes=f"{off.total_seconds() / 60:.0f}")
            return
        await self._async_engage(*want, now=now, kind=kind)

    def _detect_override(self) -> bool:
        """Has another system (e.g. the EKD HEMS) overwritten our values?"""
        d = self.hub.data or {}
        # Registers with a write running (ours or a user's change) are not compared: no false "override".
        def differs(key: str, ours: int) -> bool:
            """Only our own slot bit counts in 0x3604 (other windows may be changed by the user)."""
            if key == "charge_slot_enable":
                return (int(d[key]) & SLOT_BIT) != (ours & SLOT_BIT)
            return int(d[key]) != ours

        changed = [k for k, v in self._written.items()
                   if k in d and d[k] is not None and not self.hub.write_pending(k) and differs(k, v)]
        if not changed:
            return False
        # Step back: switch control off and forget our window.
        self._control_error = msg("gc_override", keys=", ".join(changed))
        try:
            self._log("override", self._control_error, keys=changed)
        except Exception:  # the log must never break the override handling
            _LOGGER.debug("Activity event could not be recorded", exc_info=True)
        self._logged_problem = "gc_override"
        _LOGGER.warning("Grid charging: other system overwrote %s, control switched off", changed)
        self.settings["active"] = False
        self._overridden = True
        self.hass.async_create_task(self._async_save())
        self._applied = None
        self._applied_until = None
        return True

    async def _write(self, key: str, value: Any, restore: bool = False) -> None:
        """Write one register value through the hub (with read-back check).

        ``restore`` marks writes that hand the inverter back (never blocked by the write budget).
        """
        await self.hub.async_write_value(key, value, restore=restore)

    async def _async_engage(self, start: str, end: str, pct: int, now: datetime, kind: Optional[str] = None) -> None:
        """Write charge slot 7 and switch to time-of-use mode (also for holding, at minimal power)."""
        try:
            # Fresh values; remember the original ones before the first change.
            fresh = await self.hub.async_read_values(FRESH_KEYS)
            app_mode = int(fresh["app_mode"])
            outside = int(fresh["tou_outside_mode"])
            mask = int(fresh["charge_slot_enable"])
            if self._saved is None:
                if app_mode not in RESTORABLE_MODES:
                    raise _Refused(msg("gc_mode_unrestorable", mode=app_mode))
                self._saved = {"app_mode": app_mode, "tou_outside_mode": outside}
                await self._async_save()
            # The slot itself.
            await self._write(f"charge{SLOT}_start", start)
            await self._write(f"charge{SLOT}_end", end)
            await self._write(f"charge{SLOT}_days", 1 << now.weekday())   # today only
            await self._write(f"charge{SLOT}_power", pct)
            # Self-consumption outside the slots, enable bit, time-of-use mode.
            if outside != 1:
                await self._write("tou_outside_mode", 1)
            if not mask & SLOT_BIT:
                await self._write("charge_slot_enable", mask | SLOT_BIT)
            if app_mode != 1:
                await self._write("app_mode", 1)
            self._written = {"app_mode": 1, "tou_outside_mode": 1,
                             "charge_slot_enable": mask | SLOT_BIT}
            # Activity log: a new window or a changed power, with the plan's explanation.
            try:
                kw_now, kw_max = self.charge_kw_now(), float(self.settings["charge_kw"])
                shaped = bool(self.settings.get("shape_power", True)) and (kind or "price") != "hold" \
                    and kw_now < kw_max - 1e-6
                extra = [" ", msg("gc_shaped", kw=fnum(kw_now, 1), max=fnum(kw_max, 1),
                                  min=fnum(self.min_charge_kw(), 1))] if shaped else []
                self._log("start" if self._applied is None else "change", *self.result.parts, *extra,
                          start=start, end=end, pct=pct, kw=kw_now, kw_max=kw_max, kw_min=self.min_charge_kw(),
                          shaped=shaped, next_kw=getattr(self.result, "next_kw", None),
                          power_plan=self._power_plan(dt_util.now()) or None,
                          window=kind or "price", **self._plan_data())
            except Exception:  # the log must never undo a correctly written window
                _LOGGER.debug("Activity event could not be recorded", exc_info=True)
            self._applied = (start, end, pct)
            self._applied_kind = kind or "price"
            # Absolute end of the written window.
            hh, mm = (int(x) for x in end.split(":"))
            until = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            self._applied_until = until if until > now else until + timedelta(days=1)
            self._control_error = None
            # Hint if the grid import limit is lower than the requested power.
            limit = (self.hub.data or {}).get("grid_max_charge_power")
            if isinstance(limit, (int, float)) and limit < pct:
                self._control_error = msg("gc_import_limited", limit=f"{limit:.0f}", pct=pct)
            self._error_count = 0
            _LOGGER.info("Grid charging: charge window %s–%s at %s %% set", start, end, pct)
        except Exception as err:
            # Pause, then undo whatever part was written.
            self._control_error = msg("gc_set_failed", error=getattr(err, "part", None) or str(err))
            self._pause_until = self._error_pause(now)
            _LOGGER.warning("Grid charging: %s (next attempt %s)", err, self._pause_until.strftime("%H:%M"))
            if self._saved or self._applied:
                await self._async_release("error while setting")

    async def _async_release(self, reason: str) -> None:
        """Clear our slot bit and restore app mode and 0x365F."""
        if not self.write_allowed:
            return
        try:
            # Fresh values; the slot bit is cleared in any case.
            fresh = await self.hub.async_read_values(FRESH_KEYS)
            mask = int(fresh["charge_slot_enable"])
            if mask & SLOT_BIT:
                await self._write("charge_slot_enable", mask & ~SLOT_BIT, restore=True)
            if self._saved:
                # only restore what still holds our value (otherwise another system took over)
                if int(fresh["app_mode"]) == 1 and self._saved["app_mode"] != 1:
                    await self._write("app_mode", self._saved["app_mode"], restore=True)
                if int(fresh["tou_outside_mode"]) == 1 and self._saved["tou_outside_mode"] != 1:
                    await self._write("tou_outside_mode", self._saved["tou_outside_mode"], restore=True)
            # Forget everything about our change.
            self._saved = None
            self._applied = None
            self._applied_until = None
            self._applied_kind = None
            self._written = {}
            self._overridden = False
            await self._async_save()
            # Activity log: why the window ended (the plan text explains "no block").
            try:
                self._log("stop", *(self.result.parts if reason == "no charge block active" else ()),
                          reason=RELEASE_CODES.get(reason, "other"), **self._plan_data())
            except Exception:  # the log must never break the release
                _LOGGER.debug("Activity event could not be recorded", exc_info=True)
            _LOGGER.info("Grid charging: charge window removed (%s)", reason)
        except Exception as err:
            self._control_error = msg("gc_reset_failed", error=str(err))
            self._pause_until = self._error_pause(dt_util.now())
            _LOGGER.warning("Grid charging: reset failed (%s): %s", reason, err)

    # ---------------------------------------------------------- display
    def attributes(self) -> dict[str, Any]:
        """State attributes read by the grid charging card."""
        r = self.result
        now = dt_util.now()
        # A control or price problem replaces the plan text in the header.
        problem = self._control_error or self._price_error
        shown = [problem] if problem else r.parts
        # Prices from one hour ago on; 1 marks planned intervals; then the interval's
        # own "pays off up to" price (None for past intervals).
        horizon = now - timedelta(hours=1)
        # Third value: 1 charging for price, 2 charging for the reserve only, 3 holding, 0 nothing.
        sel = {s.start for s in r.selected}
        res_only = {s.start for s in r.reserve_slots} - {s.start for s in r.priced_slots}
        held = {s.start for s in r.holds}

        def mark(start: datetime) -> int:
            """Plan mark of one interval."""
            if start in sel:
                return 2 if start in res_only else 1
            return 3 if start in held else 0

        # Fifth value: planned charging power in kW (power shaping), None where nothing is charged.
        prices = [[s.start.isoformat(), round(s.price, 2), mark(s.start), r.slot_thresholds.get(s.start),
                   (r.slot_kw or {}).get(s.start) if s.start in sel else None]
                  for s in self.slots if s.end > horizon]
        # Forecast state of charge (predictive mode), one value per 15 minutes.
        fc = lambda rows: [[t.isoformat(), v] for t, v in rows]  # noqa: E731
        step = int((self.slots[0].end - self.slots[0].start).total_seconds() // 60) if self.slots else None
        blk = lambda b: [b[0].isoformat(), b[1].isoformat()] if b else None  # noqa: E731
        return {
            "ampere_grid_charge": True,
            # "Pays off up to" for estimated hours (only while the estimate counts in the plan), for the chart.
            "est_thresholds": [[t.isoformat(), v] for t, v in sorted((r.est_thresholds or {}).items())],
            # The same line over the known intervals when the estimate does not count in the plan (display only).
            "show_thresholds": [[t.isoformat(), v] for t, v in sorted((r.show_thresholds or {}).items())],
            "mode": self.settings["mode"],
            "active": self.settings["active"],
            "write_allowed": self.write_allowed,
            # Text in the system language plus all languages for the card (viewer's language).
            "message": render(self.lang, *shown),
            "messages": render_all(*shown),
            "plan_messages": render_all(*r.parts),
            "plan_message": r.message,
            "error": render(self.lang, problem) if problem else None,
            "errors": render_all(problem) if problem else None,
            "current_price": r.current_price,
            "avg_price": r.avg_price,
            "reference_price": r.reference_price,
            "threshold": r.threshold,
            "need_kwh": r.need_kwh,
            "grid_kwh": r.grid_kwh,
            "est_cost_eur": r.est_cost_eur,
            "target_soc": self.settings["target_soc"],
            "target_auto": bool(self.settings.get("target_auto")),
            "target_auto_soc": getattr(self, "auto_target", None),
            "target_auto_why": self.auto_target_reason,
            "target_auto_ms": self.auto_target_ms,
            "adapt_caution": bool(self.settings.get("adapt_caution")),
            "shape_power": bool(self.settings.get("shape_power", True)),
            "charge_kw_now": round(self.charge_kw_now(), 2) if self.result and self.result.current_block else None,
            "min_charge_kw": self.min_charge_kw(),
            "next_kw": getattr(self.result, "next_kw", None) if self.result else None,
            "caution": self.caution(),
            "feedin_price": self.settings.get("feedin_price"),
            "misload": self.misload.summary(dt_util.now().date()),
            "target_eff": r.target_eff,
            "soc": self._soc(),
            "capacity_kwh": self.capacity_kwh(),
            "charge_kw": self.settings["charge_kw"],
            "price_limit": self.settings["price_limit"],
            "min_spread": self.settings["min_spread"],
            "pv_entity": self.pv_entity or ("forecast" if self.forecast and self.forecast.get("pv_kw") else None),
            "pv_forecast_kwh": self.pv_forecast(),
            "current_block": blk(r.current_block),
            "next_block": blk(r.next_block),
            "applied_window": list(self._applied) if self._applied else None,
            "interval_minutes": step,
            "price_source": "Tibber",
            "prices": prices,
            "predictive": bool(self.settings.get("predictive")),
            "predictive_used": r.predictive,
            "learning": self._learning(),
            "pred_margin": self.settings.get("pred_margin"),
            "soc_forecast": fc(r.soc_forecast),
            "soc_forecast_base": fc(r.soc_forecast_base),
            "empty_at": r.empty_at.isoformat() if r.empty_at else None,
            "shortfall_kwh": r.shortfall_kwh,
            # Reserve charging and holding.
            "reserve_charge": bool(self.settings.get("reserve_charge")),
            "reserve_soc": self._reserve_level,
            "reserve_need_kwh": r.reserve_need_kwh,
            "reserve_until": r.reserve_until.isoformat() if r.reserve_until and r.reserve_need_kwh > 0 else None,
            "reserve_hours": self.settings.get("reserve_hours"),
            "reserve_max_price": self.settings.get("reserve_max_price"),
            "hold": bool(self.settings.get("hold")),
            "current_hold": blk(r.current_hold),
            "next_hold": blk(r.next_hold),
            "block_kind": r.block_kind,
            "applied_kind": self._applied_kind,
            # Price connection for the house card: prices known and the last fetch without error.
            "price_ok": self._price_error is None and bool(self.slots),
        }
