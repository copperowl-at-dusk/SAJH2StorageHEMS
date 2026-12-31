"""Sensor "Backup reserve" (kWh, real-time value is recorded) with a preview for dark doldrums.

Until the automatic reserve writes the inverter, the reserve can be set by hand:
switch *Backup reserve automatic* off and choose *Backup reserve manual*
(on-grid discharge limit 0x3644 in %). The integration writes that value and
writes it again when something else (for example another HEMS) changes it.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta
from typing import Any, Optional

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfEnergy
from homeassistant.core import callback
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_BATTERY_NOMINAL_CAPACITY_KWH, DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH, DOMAIN
from .control_entity import async_check_user, ha_error
from .i18n import language_of, tagged
from .registers import RegisterValueError
from .learning import DAILY_LOAD_DAYS
from .learning import item as learning_item
from .reserve import MIN_SOC_FLOOR, DailyLoadLearner, backup_kwh, forecast_points, need_kwh, reserve_soc_for

DEFAULT_THRESHOLD = 50.0   # % dark-doldrums probability
MANUAL_MIN, MANUAL_MAX = MIN_SOC_FLOOR, 95.0   # % range of the manual reserve (0x3644)
MIN_SOC_MAX = 80.0                       # % highest minimum state of charge (range of the SAJ app)
BACKUP_MIN = 10.0                       # % lowest reserve in backup mode (0x3651)
REWRITE_EVERY = timedelta(minutes=10)   # first rewrite after another system changed a confirmed value
REWRITE_MAX = timedelta(hours=6)        # the interval doubles with every further change, up to this
RETRY_FIRST = timedelta(minutes=5)      # first retry after a failed write; doubles up to RETRY_MAX
RETRY_MAX = timedelta(hours=2)

_LOGGER = logging.getLogger(__name__)


def _num(v: Any) -> Optional[float]:
    """Float or None for anything that is not a number."""
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


class ReserveModel:
    """Holds learned values (daily load) and the threshold; used by the sensor and the number."""

    def __init__(self, hass, entry, hub, forecast, balance=None) -> None:
        """Keep references; stored values are loaded in async_setup."""
        self.hass, self.entry, self.hub, self.forecast = hass, entry, hub, forecast
        self.balance = balance
        self._store = Store(hass, 1, f"{DOMAIN}.reserve.{entry.entry_id}")
        self.learner = DailyLoadLearner()
        self.threshold = DEFAULT_THRESHOLD
        self._listeners: list = []
        # Manual reserve: on = the integration keeps 0x3644 at manual_soc.
        self.manual = False
        self.manual_soc: Optional[float] = None
        self.manual_error: Optional[str] = None
        self.manual_written: Optional[datetime] = None
        self._last_try: Optional[datetime] = None
        self._writing = False
        self._dirty = False                       # a newer value arrived while writing
        self._confirmed_soc: Optional[float] = None   # last value the inverter confirmed by read-back
        self._fail_count = 0                          # failed writes in a row (backoff)
        self._retry_at: Optional[datetime] = None     # no new attempt before this time
        self._rule_block: Optional[tuple] = None      # (target, off-grid, upper) that broke a SOC rule
        self._fights = 0                              # rewrites after changes by another system
        self._unsub_hub = None
        # Feedback of the inverter: grid state transitions and last seen limits.
        self._island_since: Optional[datetime] = None
        self._last_status: Optional[int] = None
        self._mismatch_logged: Optional[float] = None   # target value whose mismatch was logged
        # Backup mode: on = the integration set app mode 2 (Backup) with backup_soc in 0x3651.
        self.backup_on = False
        self.backup_soc: Optional[float] = None
        self.backup_prev_mode: Optional[int] = None    # app mode to go back to when backup is switched off
        # Minimum state of charge set in the expert dashboard (None = not set; then the inverter value counts).
        self.min_ongrid: Optional[float] = None
        self.min_offgrid: Optional[float] = None

    async def async_setup(self) -> None:
        """Load learned daily loads and the threshold."""
        stored = await self._store.async_load() or {}
        self.learner = DailyLoadLearner(stored.get("learner"))
        self.manual = bool(stored.get("manual", False))
        soc = _num(stored.get("manual_soc"))
        # Stored values are checked again (a damaged or edited store must not bypass the limits).
        self.manual_soc = soc if soc is not None and MANUAL_MIN <= soc <= MANUAL_MAX else None
        self.backup_on = bool(stored.get("backup_on", False))
        bsoc = _num(stored.get("backup_soc"))
        self.backup_soc = bsoc if bsoc is not None and BACKUP_MIN <= bsoc <= 100 else None
        prev = stored.get("backup_prev_mode")
        self.backup_prev_mode = prev if prev in (0, 1) else None
        for attr in ("min_ongrid", "min_offgrid"):
            v = _num(stored.get(attr))
            setattr(self, attr, v if v is not None and MIN_SOC_FLOOR <= v <= MIN_SOC_MAX else None)
        thr = _num(stored.get("threshold"))
        self.threshold = thr if thr is not None and 0 <= thr <= 100 else DEFAULT_THRESHOLD
        # Watch every poll here (not through a sensor, which might be disabled).
        add = getattr(self.hub, "async_add_listener", None)
        self._unsub_hub = add(self.feed) if callable(add) else None

    def _data(self) -> dict[str, Any]:
        """Stored state."""
        return {"learner": self.learner.to_store(), "threshold": self.threshold,
                "manual": self.manual, "manual_soc": self.manual_soc, "backup_on": self.backup_on,
                "backup_soc": self.backup_soc, "backup_prev_mode": self.backup_prev_mode,
                "min_ongrid": self.min_ongrid, "min_offgrid": self.min_offgrid}

    async def async_unload(self) -> None:
        """Stop watching and save at once (a reload reads the store right away)."""
        if self._unsub_hub:
            self._unsub_hub()
            self._unsub_hub = None
        try:
            await self._store.async_save(self._data())
        except Exception:  # noqa: BLE001 - best effort
            _LOGGER.debug("Reserve store not saved on unload", exc_info=True)

    async def _async_save_now(self) -> None:
        """Save a change by the user immediately."""
        try:
            await self._store.async_save(self._data())
        except Exception:  # noqa: BLE001 - the delayed save follows anyway
            self._save()

    def _save(self) -> None:
        """Save delayed by 30 s (the learner changes with every poll)."""
        self._store.async_delay_save(self._data, 30)

    def _notify(self) -> None:
        """Tell the entities to write their state."""
        for cb in list(self._listeners):
            cb()

    async def async_set_manual(self, on: bool) -> None:
        """Switch the manual reserve on (write manual_soc now) or off (leave the inverter value as it is)."""
        self.manual = bool(on)
        if self.manual and self.manual_soc is None:
            # Start from the value the inverter has now.
            self.manual_soc = _num((self.hub.data or {}).get("ongrid_discharge_depth"))
        self.manual_error = None
        self._reset_backoff()
        await self._async_save_now()
        self._notify()
        if self.manual:
            await self.async_apply(raise_errors=True)

    async def async_set_backup(self, on: bool) -> None:
        """Switch the backup mode on (0x3651 = backup_soc, app mode 2) or off (app mode back to the one before).

        While a grid-charging window runs (time mode), only the mode it restores afterwards is changed.
        """
        d = self.hub.data or {}
        mode = d.get("app_mode")
        gc = self.hass.data.get(DOMAIN, {}).get(self.entry.entry_id, {}).get("gridcharge")
        saved = getattr(gc, "_saved", None) if gc is not None else None
        if on:
            if self.backup_soc is None:
                cur = _num(d.get("backup_reserve_soc"))
                self.backup_soc = cur if cur is not None and BACKUP_MIN <= cur <= 100 else 80.0
            before = saved.get("app_mode") if saved else mode
            # Only self-use and time mode are restored (the battery never feeds the grid).
            if before is not None and int(before) in (0, 1):
                self.backup_prev_mode = int(before)
            await self.hub.async_write_value("backup_reserve_soc", self.backup_soc)
            want = 2
        else:
            want = self.backup_prev_mode if self.backup_prev_mode in (0, 1) else 0
        if saved:
            saved["app_mode"] = want
        elif mode is None or int(mode) != want:
            await self.hub.async_write_value("app_mode", want)
        self.backup_on = on
        self._log("backup_mode_on" if on else "backup_mode_off", soc=self.backup_soc, mode=want)
        self._save()
        self._notify()

    async def async_set_backup_soc(self, value: float) -> None:
        """Reserve in backup mode (0x3651); written at once while the backup mode is on."""
        fv = float(value)
        if not math.isfinite(fv):
            raise ha_error(tagged(ValueError, language_of(self.hass), "value_not_finite", name="backup_soc"))
        self.backup_soc = float(round(max(BACKUP_MIN, min(100.0, fv))))
        if self.backup_on:
            await self.hub.async_write_value("backup_reserve_soc", self.backup_soc)
        self._save()
        self._notify()

    def _reset_backoff(self) -> None:
        """A new choice by the user: forget failures and fights of the old target."""
        self._fail_count, self._retry_at, self._rule_block, self._fights = 0, None, None, 0

    def floor_ongrid(self) -> float:
        """Lowest on-grid discharge limit the integration writes: the set minimum, at least 10 %."""
        return max(MIN_SOC_FLOOR, self.min_ongrid or MIN_SOC_FLOOR)

    def effective_min(self, key: str) -> Optional[float]:
        """The minimum shown on the cards: set value, else the inverter value."""
        own = self.min_ongrid if key == "ongrid_discharge_depth" else self.min_offgrid
        return own if own is not None else _num((self.hub.data or {}).get(key))

    async def async_set_min_soc(self, key: str, value: float, user_id: Optional[str] = None) -> None:
        """Set a minimum state of charge (expert dashboard) and write it to the inverter.

        Off-grid: 0x3645 is written directly.  On-grid: the minimum is the lowest value 0x3644
        may take – it is written directly unless the manual reserve holds a higher value; a lower
        manual reserve is raised to it.
        """
        fv = float(value)
        if not math.isfinite(fv):
            raise ha_error(tagged(ValueError, language_of(self.hass), "value_not_finite", name=key))
        fv = float(round(max(MIN_SOC_FLOOR, min(MIN_SOC_MAX, fv))))
        if key == "offgrid_discharge_depth":
            await self.hub.async_write_value(key, fv, user_id=user_id)
            self.min_offgrid = fv
        else:
            self.min_ongrid = fv
            if self.manual:
                if self.manual_soc is None or self.manual_soc < fv:
                    self.manual_soc = fv
                    self._reset_backoff()
                    await self.async_apply(raise_errors=True)
            else:
                await self.hub.async_write_value(key, fv, user_id=user_id)
        await self._async_save_now()
        self._notify()

    async def async_set_manual_soc(self, value: float) -> None:
        """Set the manual reserve (on-grid discharge limit in %) and write it if manual is on."""
        fv = float(value)
        if not math.isfinite(fv):
            raise ha_error(tagged(ValueError, language_of(self.hass), "value_not_finite", name="manual_soc"))
        self.manual_soc = float(round(max(self.floor_ongrid(), min(MANUAL_MAX, fv))))
        self.manual_error = None
        self._reset_backoff()
        await self._async_save_now()
        self._notify()
        if self.manual:
            await self.async_apply(raise_errors=True)

    async def async_apply(self, raise_errors: bool = False) -> None:
        """Write the manual reserve to 0x3644 if it differs from the inverter value.

        Args:
            raise_errors: True for a change by the user (the error goes back to the UI);
                the poll path only records the error.
        """
        if not self.manual or self.manual_soc is None:
            return
        if self._writing:
            # A write is running: the newest value follows right after it (no lost change, no false "differs").
            self._dirty = True
            self._notify()
            return
        if not getattr(self.hub, "write_enabled", False):
            current = _num((self.hub.data or {}).get("ongrid_discharge_depth"))
            if current is None or abs(current - self.manual_soc) >= 0.5:
                self.manual_error = "write_disabled"
                self._notify()
            return
        self._writing = True
        try:
            while True:
                self._dirty = False
                target = self.manual_soc
                current = _num((self.hub.data or {}).get("ongrid_discharge_depth"))
                if target is None or not self.manual:
                    break
                if current is not None and abs(current - target) < 0.5:
                    self._confirmed_soc = target
                    break
                self._last_try = dt_util.utcnow()
                try:
                    await self.hub.async_write_value("ongrid_discharge_depth", target)
                    self.manual_error = None
                    self.manual_written = dt_util.utcnow()
                    self._confirmed_soc = target
                    self._fail_count, self._retry_at, self._rule_block = 0, None, None
                    self._log("reserve_set", target=target)
                    _LOGGER.info("Backup reserve set by hand: on-grid discharge limit %s %%", target)
                except Exception as err:  # noqa: BLE001 - range rule, verify or transport error
                    self.manual_error = str(err) or type(err).__name__
                    if isinstance(err, RegisterValueError):
                        # A rule violation does not heal by retrying: wait until a limit or the target changes.
                        d = self.hub.data or {}
                        self._rule_block = (target, _num(d.get("offgrid_discharge_depth")), _num(d.get("charge_upper_limit")))
                    else:
                        self._fail_count += 1
                        wait = min(RETRY_FIRST * (2 ** (self._fail_count - 1)), RETRY_MAX)
                        self._retry_at = dt_util.utcnow() + wait
                    if self._dirty:
                        continue   # the user already chose another value: try that one
                    if raise_errors:
                        raise ha_error(err) from err
                    _LOGGER.warning("Backup reserve could not be written: %s", err)
                    break
                # Changed again while writing: write the newest value as well.
                if not self._dirty or self.manual_soc == target:
                    break
        finally:
            self._writing = False
            self._dirty = False
            self._notify()

    async def async_set_threshold(self, value: float) -> None:
        """Set the dark-doldrums threshold (0–100 %) and update the entities."""
        fv = float(value)
        if not math.isfinite(fv):
            raise ha_error(tagged(ValueError, language_of(self.hass), "value_not_finite", name="threshold"))
        self.threshold = max(0.0, min(100.0, fv))
        self._save()
        self._notify()

    @callback
    def async_add_listener(self, cb):
        """Register an entity callback; returns the function that removes it."""
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def capacity(self) -> Optional[float]:
        """Battery capacity in kWh from voltage × Ah, else the configured value."""
        d = self.hub.data or {}
        v, ah = _num(d.get("battery_1_voltage")), _num(d.get("battery_capacity_ah"))
        if v and ah:
            return round(v * ah / 1000.0, 1)
        return _num(self.entry.data.get(CONF_BATTERY_NOMINAL_CAPACITY_KWH, DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH))

    def feed(self) -> None:
        """Pass the current "load today" counter to the learner."""
        d = self.hub.data or {}
        if self.learner.update(dt_util.now().date(), _num(d.get("e_load_today"))):
            self._save()
        self._watch_grid(d)
        self._watch_confirm(d)
        # Manual reserve: write again if the inverter value was changed elsewhere (at most every 10 min).
        if self.manual and self.manual_soc is not None and not self._writing:
            cur = _num(d.get("ongrid_discharge_depth"))
            now = dt_util.utcnow()
            if cur is not None and abs(cur - self.manual_soc) >= 0.5:
                block = (self.manual_soc, _num(d.get("offgrid_discharge_depth")), _num(d.get("charge_upper_limit")))
                if self._rule_block is not None and self._rule_block == block:
                    return                                   # breaks a SOC rule: no retry until something changes
                if self._retry_at is not None and now < self._retry_at:
                    return                                   # backoff after failed writes
                if self._confirmed_soc == self.manual_soc:
                    # Another system changed a confirmed value: rewrite after 10 min, doubling up to 6 h.
                    interval = min(REWRITE_EVERY * (2 ** self._fights), REWRITE_MAX)
                    if self._last_try is not None and now - self._last_try < interval:
                        return
                    self._fights += 1
                self.hass.async_create_task(self.async_apply())

    def _log(self, kind: str, *parts: Any, **data: Any) -> None:
        """Record an event in the activity log (never raises)."""
        try:
            from .activity import SRC_SYSTEM, activity_for

            log = activity_for(self.hass, self.entry.entry_id)
            if log is not None:
                log.add(SRC_SYSTEM, kind, *parts, **data)
        except Exception:  # noqa: BLE001 - the log is an aid only
            _LOGGER.debug("Activity event not recorded", exc_info=True)

    def _watch_grid(self, d: dict[str, Any]) -> None:
        """Log the start and end of off-grid operation (inverter state 3 = off-grid)."""
        try:
            status = int(d.get("devicestatus_raw"))
        except (TypeError, ValueError):
            return
        prev, self._last_status = self._last_status, status
        soc = _num(d.get("battery_1_soc"))
        # An episode starts with off-grid (also on the first poll after a start during a power cut)
        # and ends only when on-grid is seen again (short waiting or fault states inside a cut do not split it).
        if status == 3 and self._island_since is None and prev != 3:
            self._island_since = dt_util.utcnow()
            self._log("island_start", soc=soc)
        elif status == 4 and self._island_since is not None:
            minutes = round((dt_util.utcnow() - self._island_since).total_seconds() / 60)
            self._island_since = None
            self._log("island_end", soc=soc, minutes=minutes)

    def _watch_confirm(self, d: dict[str, Any]) -> None:
        """Log once when the inverter reports another value than the manual reserve."""
        cur = _num(d.get("ongrid_discharge_depth"))
        if self._writing or self._dirty or self.hub_pending("ongrid_discharge_depth"):
            return
        if not self.manual or self.manual_soc is None or cur is None:
            self._mismatch_logged = None
            return
        if abs(cur - self.manual_soc) >= 0.5 and self._confirmed_soc == self.manual_soc:
            # Once per target value, not on every failed rewrite.
            if self._mismatch_logged != self.manual_soc:
                self._mismatch_logged = self.manual_soc
                self._log("reserve_mismatch", target=self.manual_soc, actual=cur)
        else:
            self._mismatch_logged = None

    def _check_row(self, key: str, actual: Optional[float], d: dict[str, Any],
                   read_at: Optional[datetime]) -> tuple[str, Optional[str]]:
        """Status of a limit that is only read: ok, stale (read too long ago) or warn (does not fit the others)."""
        if read_at is not None and dt_util.utcnow() - read_at > timedelta(minutes=15):
            return "stale", None
        ongrid = _num(d.get("ongrid_discharge_depth"))
        if key == "offgrid_discharge_depth" and actual is not None and ongrid is not None and actual > ongrid:
            return "warn", "island_above"
        if key == "charge_upper_limit" and actual is not None:
            gc = self.hass.data.get(DOMAIN, {}).get(self.entry.entry_id, {}).get("gridcharge")
            tgt = gc.target_effective() if gc is not None and hasattr(gc, "target_effective") else None
            if tgt is not None and actual < tgt:
                return "warn", "upper_below_target"
        return "ok", None

    def hub_pending(self, key: str) -> bool:
        """True while the hub writes this register (from any entity or controller)."""
        fn = getattr(self.hub, "write_pending", None)
        return bool(fn(key)) if callable(fn) else False

    def _mode_stable(self, set_mode: Any) -> bool:
        """True once the set app mode has been the same for more than 6 minutes (one slow read cycle)."""
        now = dt_util.utcnow()
        if set_mode != getattr(self, "_mode_seen", None):
            self._mode_seen, self._mode_seen_at = set_mode, now
        return now - self._mode_seen_at > timedelta(minutes=6)

    def limits_read_at(self) -> Optional[datetime]:
        """Wall-clock time the limit registers were last read (config group of the hub)."""
        t = getattr(self.hub, "config_read_at", None)
        return t.replace(microsecond=0) if isinstance(t, datetime) else None

    def feedback(self) -> dict[str, Any]:
        """What the inverter reports back: grid state, app mode, limits (target against actual), backup energy."""
        d = self.hub.data or {}
        try:
            status = int(d.get("devicestatus_raw"))
        except (TypeError, ValueError):
            status = None
        grid = "island" if status == 3 else "grid" if status == 4 else "fault" if status == 5 else "other" if status is not None else None
        cap = self.capacity()
        soc = _num(d.get("battery_1_soc"))
        offgrid = _num(d.get("offgrid_discharge_depth"))
        available = round(max(0.0, (soc - offgrid) / 100.0 * cap), 2) if soc is not None and offgrid is not None and cap else None
        set_mode, active_mode = d.get("app_mode"), d.get("set_app_mode")
        read_at = self.limits_read_at()
        writes = getattr(self.hub, "confirmed_writes", None) or {}
        rows = []
        for key, addr in (("ongrid_discharge_depth", "0x3644"), ("offgrid_discharge_depth", "0x3645"),
                          ("charge_upper_limit", "0x3646"), ("backup_reserve_soc", "0x3651")):
            actual = _num(d.get(key))
            own = key == "ongrid_discharge_depth" and self.manual
            target = self.manual_soc if own else None
            if key == "backup_reserve_soc" and self.backup_on and self.backup_soc is not None:
                target = self.backup_soc
            written = None if own or target is not None else writes.get(key)
            if written is not None:
                # Written through the integration (entity, service or strategy): compare with that value.
                target = _num(written[1])
            if target is None:
                state = "read" if actual is not None else "missing"
            elif self.hub_pending(key) or (own and (self._writing or self._dirty)):
                state = "pending"
            elif actual is not None and abs(actual - target) < 0.5:
                state = "ok"
            else:
                state = "mismatch"
            row = {"key": key, "address": addr, "target": target, "actual": actual, "state": state}
            if state == "ok" and own and self.manual_written:
                row["confirmed"] = self.manual_written.isoformat()
            elif state == "ok" and written is not None:
                row["confirmed"] = written[0].isoformat()
            if state == "read" and read_at:
                row["read_at"] = read_at.isoformat()
            if state == "read":
                row["check"], hint = self._check_row(key, actual, d, read_at)
                if hint:
                    row["hint"] = hint
            if state == "mismatch":
                # "Changed by another system" only if the inverter had confirmed exactly this target before.
                row["reason"] = ("changed" if written is not None else
                                 self.manual_error or ("changed" if self._confirmed_soc == target else "not_written"))
            rows.append(row)
        return {
            "grid": grid, "status_raw": status, "since": self._island_since.isoformat() if self._island_since else None,
            "app_mode": set_mode, "app_mode_active": active_mode,
            # The active mode (0x4022) is read every 5 min, the set one right after a change: compare only then.
            "app_mode_differs": (set_mode is not None and active_mode is not None and set_mode != active_mode
                                 and self._mode_stable(set_mode)),
            "soc": soc, "available_kwh": available, "rows": rows,
            "confirmed": None if not self.manual else all(r["state"] == "ok" for r in rows if r["key"] == "ongrid_discharge_depth"),
            "limits_read_at": read_at.isoformat() if read_at else None,
        }

    def fallback_daily(self) -> Optional[float]:
        """Before the first learned days: monthly load ÷ days passed."""
        d = self.hub.data or {}
        month = _num(d.get("e_load_month"))
        day = dt_util.now().day
        if month and day > 1:
            return round((month - (_num(d.get("e_load_today")) or 0.0)) / (day - 1), 2)
        return None

    def snapshot(self) -> dict[str, Any]:
        """Current reserve, 12-hour need, needed limit and preview points."""
        d = self.hub.data or {}
        cap = self.capacity()
        ongrid, offgrid = _num(d.get("ongrid_discharge_depth")), _num(d.get("offgrid_discharge_depth"))
        upper = _num(d.get("charge_upper_limit"))
        now_kwh = backup_kwh(ongrid, offgrid, cap)
        # preferably: learned night load per hour × 12 h (daily balance) × 1.2, else daily load
        learned = (self.balance.info.get("need_12h_kwh") if self.balance else None)
        need = round(learned * 1.2, 2) if learned else need_kwh(self.learner.values, self.fallback_daily())
        soc_needed = reserve_soc_for(need, cap, offgrid, upper, self.floor_ongrid()) if need and cap else None
        # Preview from the dark-doldrums series of the outer control loop.
        df = self.forecast.get("dunkelflaute") if self.forecast else None
        pts = df.points(dt_util.now()) if df else []
        return {
            "kwh": now_kwh, "capacity": cap, "ongrid": ongrid, "offgrid": offgrid,
            "min_ongrid": self.effective_min("ongrid_discharge_depth"),
            "min_offgrid": self.effective_min("offgrid_discharge_depth"),
            "need": need, "soc_needed": soc_needed,
            "points": forecast_points(pts, self.threshold / 100.0, now_kwh,
                                      backup_kwh(soc_needed, offgrid, cap) if soc_needed else None),
        }


class BackupReserveSensor(CoordinatorEntity, SensorEntity):
    """State: backup reserve in kWh (recorded as a real-time value)."""

    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_device_class = SensorDeviceClass.ENERGY_STORAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:battery-lock"
    _unrecorded_attributes = frozenset({"forecast_points", "daily_loads", "feedback", "learning"})
    _attr_has_entity_name = True
    _attr_translation_key = "backup_reserve"

    def __init__(self, model: ReserveModel, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the hub (limits) and the model."""
        super().__init__(coordinator=model.hub)
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_backup_reserve"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Also update when the threshold, the forecast or the balance changes."""
        await super().async_added_to_hass()
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))
        if self.model.forecast:
            self.async_on_remove(self.model.forecast.async_add_listener(self.async_write_ha_state))
        if self.model.balance:
            self.async_on_remove(self.model.balance.async_add_listener(self.async_write_ha_state))

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write the state after every poll (the model itself watches the hub)."""
        super()._handle_coordinator_update()

    @property
    def native_value(self) -> Optional[float]:
        """Current value shown by Home Assistant."""
        return self.model.snapshot()["kwh"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Limits, need, learned days and the preview for the card."""
        s = self.model.snapshot()
        return {
            "ampere_backup_reserve": True,
            "reserve_soc": s["ongrid"],
            "offgrid_soc": s["offgrid"],
            "min_soc_ongrid": s["min_ongrid"],
            "min_soc_offgrid": s["min_offgrid"],
            "min_soc_floor": MIN_SOC_FLOOR,
            "capacity_kwh": s["capacity"],
            "need_12h_kwh": s["need"],
            "need_source": "night" if self.model.balance and self.model.balance.info.get("need_12h_kwh") else "daily",
            "reserve_soc_needed": s["soc_needed"],
            "dunkelflaute_threshold": self.model.threshold,
            "learned_days": len(self.model.learner.days),
            "daily_loads": self.model.learner.days,
            "forecast_points": s["points"],
            "learning": [learning_item("daily_load", min(len(self.model.learner.days), DAILY_LOAD_DAYS), DAILY_LOAD_DAYS)],
            "reserve_mode": "manual" if self.model.manual else "auto",
            "manual_soc": self.model.manual_soc,
            "manual_kwh": backup_kwh(self.model.manual_soc, s["offgrid"], s["capacity"]) if self.model.manual_soc is not None else None,
            "manual_error": self.model.manual_error,
            "manual_written": self.model.manual_written.isoformat() if self.model.manual_written else None,
            "backup_mode_on": self.model.backup_on,
            "backup_mode_soc": self.model.backup_soc,
            "write_allowed": bool(getattr(self.model.hub, "write_enabled", False)),
            "feedback": self.model.feedback(),
        }


class DunkelflauteThresholdNumber(NumberEntity):
    """Probability from which the preview raises the reserve."""

    _attr_should_poll = False
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 5
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:weather-cloudy-alert"
    _attr_has_entity_name = True
    _attr_translation_key = "dunkelflaute_threshold"

    def __init__(self, model: ReserveModel, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the reserve model."""
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_dunkelflaute_threshold"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the model changes."""
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> float:
        """Current value shown by Home Assistant."""
        return self.model.threshold

    async def async_set_native_value(self, value: float) -> None:
        """Pass the new value to the controller (clamped there)."""
        await async_check_user(self)
        await self.model.async_set_threshold(value)


class BackupReserveAutoSwitch(SwitchEntity):
    """On: reserve from the calculation (nothing written yet). Off: the manual reserve is written to 0x3644."""

    _attr_should_poll = False
    _attr_icon = "mdi:battery-sync"
    _attr_has_entity_name = True
    _attr_translation_key = "backup_reserve_auto"

    def __init__(self, model: ReserveModel, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the reserve model."""
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_backup_reserve_auto"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the model changes."""
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))

    @property
    def is_on(self) -> bool:
        """True while the automatic (calculated) reserve applies."""
        return not self.model.manual

    async def async_turn_on(self, **kwargs) -> None:
        """Back to automatic: the inverter keeps its current value."""
        await async_check_user(self)
        await self.model.async_set_manual(False)

    async def async_turn_off(self, **kwargs) -> None:
        """Manual reserve: write the chosen value."""
        await async_check_user(self)
        await self.model.async_set_manual(True)


class BackupReserveManualNumber(NumberEntity):
    """Manual backup reserve as on-grid discharge limit in % (written while automatic is off)."""

    _attr_should_poll = False
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = MANUAL_MIN
    _attr_native_max_value = MANUAL_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:battery-lock"
    _attr_has_entity_name = True
    _attr_translation_key = "backup_reserve_manual_soc"

    def __init__(self, model: ReserveModel, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the reserve model."""
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_backup_reserve_manual_soc"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the model changes."""
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> Optional[float]:
        """Chosen reserve, else the inverter value."""
        if self.model.manual_soc is not None:
            return self.model.manual_soc
        return _num((self.model.hub.data or {}).get("ongrid_discharge_depth"))

    async def async_set_native_value(self, value: float) -> None:
        """Pass the new value to the model (clamped and written there)."""
        await async_check_user(self)
        await self.model.async_set_manual_soc(value)


class BackupConfirmedSensor(CoordinatorEntity, BinarySensorEntity):
    """Problem while the inverter reports another on-grid discharge limit than the manual reserve."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_has_entity_name = True
    _attr_translation_key = "backup_reserve_mismatch"
    _attr_icon = "mdi:battery-alert-variant-outline"

    def __init__(self, model: ReserveModel, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the hub (limits) and the model."""
        super().__init__(coordinator=model.hub)
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_backup_reserve_mismatch"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Also update when the model changes (write, switch)."""
        await super().async_added_to_hass()
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))

    _last: bool = False

    @property
    def is_on(self) -> bool:
        """On = the inverter reports another value than the manual reserve (off in automatic; unchanged while writing)."""
        f = self.model.feedback()
        if f["confirmed"] is None:
            self._last = False
        elif not any(r["state"] == "pending" for r in f["rows"] if r["key"] == "ongrid_discharge_depth"):
            self._last = not f["confirmed"]
        return self._last

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Target and actual value."""
        row = self.model.feedback()["rows"][0]
        return {"target": row["target"], "actual": row["actual"], "reason": row.get("reason")}


class BackupEnergySensor(CoordinatorEntity, SensorEntity):
    """Energy available in a power cut: (state of charge − off-grid limit) × capacity."""

    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_device_class = SensorDeviceClass.ENERGY_STORAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _attr_has_entity_name = True
    _attr_translation_key = "backup_energy"
    _attr_icon = "mdi:home-battery-outline"

    def __init__(self, model: ReserveModel, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the hub and the model."""
        super().__init__(coordinator=model.hub)
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_backup_energy"
        self._attr_device_info = device_info

    @property
    def native_value(self) -> Optional[float]:
        """Available backup energy in kWh."""
        return self.model.feedback()["available_kwh"]


class BackupModeSwitch(SwitchEntity):
    """On: app mode Backup with the reserve 0x3651. Off: back to the app mode before."""

    _attr_should_poll = False
    _attr_icon = "mdi:home-battery"
    _attr_has_entity_name = True
    _attr_translation_key = "backup_mode_active"

    def __init__(self, model: ReserveModel, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the reserve model."""
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_backup_mode_active"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the model changes."""
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))

    @property
    def is_on(self) -> bool:
        """True while the integration keeps the backup mode."""
        return self.model.backup_on

    async def async_turn_on(self, **kwargs) -> None:
        """Backup mode with the chosen reserve."""
        await async_check_user(self)
        await self.model.async_set_backup(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Back to the app mode before."""
        await async_check_user(self)
        await self.model.async_set_backup(False)


class BackupModeSocNumber(NumberEntity):
    """Reserve in backup mode in % (0x3651), written while the backup mode is on."""

    _attr_should_poll = False
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = BACKUP_MIN
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:battery-heart"
    _attr_has_entity_name = True
    _attr_translation_key = "backup_mode_soc"

    def __init__(self, model: ReserveModel, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the reserve model."""
        self.model = model
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_backup_mode_soc"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the model changes."""
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> Optional[float]:
        """Chosen reserve, else the value read from the inverter."""
        return self.model.backup_soc if self.model.backup_soc is not None else _num((self.model.hub.data or {}).get("backup_reserve_soc"))

    async def async_set_native_value(self, value: float) -> None:
        """Store (and write while the backup mode is on)."""
        await async_check_user(self)
        await self.model.async_set_backup_soc(value)


class MinSocNumber(NumberEntity):
    """Minimum state of charge on the grid (0x3644) or in off-grid operation (0x3645), expert dashboard.

    At least 10 %, at most 80 % (range of the SAJ app).  Written only while expert mode is unlocked.
    The on-grid minimum is also the lowest value of the manual and the calculated reserve.
    """

    _attr_should_poll = False
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = MIN_SOC_FLOOR
    _attr_native_max_value = MIN_SOC_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX
    _attr_has_entity_name = True

    def __init__(self, model: ReserveModel, key: str, entry_id: str, device_info: dict[str, Any]) -> None:
        self.model, self.key = model, key
        ongrid = key == "ongrid_discharge_depth"
        self._attr_translation_key = "min_soc_ongrid" if ongrid else "min_soc_offgrid"
        self._attr_icon = "mdi:battery-arrow-down-outline" if ongrid else "mdi:home-battery-outline"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{self._attr_translation_key}"
        self._attr_device_info = device_info
        self._register = "0x3644" if ongrid else "0x3645"

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))
        add = getattr(self.model.hub, "async_add_listener", None)
        if callable(add):
            self.async_on_remove(add(self.async_write_ha_state))

    @property
    def native_value(self) -> Optional[float]:
        return self.model.effective_min(self.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        hub = self.model.hub
        return {"tier": "expert", "register": self._register,
                "writable_now": bool(getattr(hub, "expert_unlocked", False) and getattr(hub, "write_enabled", False)),
                "plausible": True, "inverter_value": _num((hub.data or {}).get(self.key)),
                "description": "Mindestfüllstand netzgekoppelt (untere Grenze der Reserve)"
                if self.key == "ongrid_discharge_depth" else "Mindestfüllstand Inselbetrieb (Entladegrenze bei Netzausfall)"}

    async def async_set_native_value(self, value: float) -> None:
        user_id = await async_check_user(self)
        hub = self.model.hub
        if not (getattr(hub, "expert_unlocked", False) and getattr(hub, "write_enabled", False)):
            raise ha_error(tagged(PermissionError, language_of(self.hass), "expert_locked", name=self.name or self.key))
        try:
            await self.model.async_set_min_soc(self.key, value, user_id=user_id)
        except RegisterValueError as err:
            raise ha_error(err) from err
        except Exception as err:  # noqa: BLE001 - write refusals of the hub (rules, budget) as a message
            from .hub import WriteNotAllowedError

            if isinstance(err, WriteNotAllowedError):
                raise ha_error(err) from err
            raise
