"""Solar charge shifting inside Home Assistant (part 2b).

Default: plan only.  With the switch "Solar shift control" (and writing
allowed in the options) the integration sets the battery charge power limit
(0x364D) to the brake power during the brake phase and afterwards restores the
value it read before – at most two writes per day.  The limit is also restored
when Home Assistant stops.
"""

from __future__ import annotations

import asyncio
import logging
import math
from datetime import timedelta
from typing import Any, Callable, Optional

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .learning import SHIFT_DAYS
from .learning import item as learning_item
from .const import (
    CONF_BATTERY_NOMINAL_CAPACITY_KWH,
    CONF_INVERTER_NOMINAL_POWER_KW,
    CONF_PV_NOMINAL_POWER_KW,
    DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
    DEFAULT_INVERTER_NOMINAL_POWER_KW,
    DEFAULT_PV_NOMINAL_POWER_KW,
    DOMAIN,
)
from .activity import SRC_SHIFT, activity_for
from .control_entity import async_check_user, ha_error
from .i18n import language_of, msg, render, render_all, t, tagged
from .shift import REASON_TIME, DayState, ShiftInput, ShiftResult, adapt_offset, mean_time, reason_part, reason_text, sanitize_store, step

_LOGGER = logging.getLogger(__name__)

# Register written during the brake phase.
LIMIT_KEY = "bat_charge_power_limit"
# Default settings and their allowed ranges.
SETTINGS = {"mode": "off", "active": False, "brake_kw": 1.0, "latest_release": 14.0, "export_limit_pct": 60.0}
LIMITS = {"brake_kw": (0.2, 6.0), "latest_release": (11.0, 16.0), "export_limit_pct": (30.0, 100.0)}
# Mode options (translated by Home Assistant through the select's translation key).
MODES = ("off", "auto")
# Number entities: key, unit, min, max, step, icon.
NUMBERS = (
    ("brake_kw", "kW", 0.2, 6.0, 0.1, "mdi:speedometer-slow"),
    ("latest_release", "h", 11.0, 16.0, 0.5, "mdi:clock-end"),
    ("export_limit_pct", "%", 30.0, 100.0, 5.0, "mdi:transmission-tower-export"),
)


def _num(value: Any) -> Optional[float]:
    """Float or None for anything that is not a number."""
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


class ShiftController:
    """Runs the shifting logic every minute and writes the brake if allowed."""

    def __init__(self, hass: HomeAssistant, entry, hub, balance, gridcharge=None) -> None:
        """Keep references; nothing is read or written until async_setup."""
        self.hass, self.entry, self.hub, self.balance, self.gridcharge = hass, entry, hub, balance, gridcharge
        self.settings: dict[str, Any] = dict(SETTINGS)
        self.state: Optional[DayState] = None
        self.offset_min = 0
        self.history: list[dict[str, Any]] = []     # last days: decision, release, learning
        self.saved_limit: Optional[float] = None    # set = brake active (single source of truth)
        self.pending: list[dict[str, Any]] = []     # finished days whose balance is still missing
        self._applied_pct: Optional[float] = None
        self._attempted_pct: Optional[float] = None  # last brake value sent (answer may have been lost)
        self.error: Optional[list] = None   # problem as language-neutral message part
        self.result = ShiftResult("off", t(self.lang, "sh_off"), parts=[msg("sh_off")])
        self._store = Store(hass, 1, f"{DOMAIN}.shift.{entry.entry_id}")
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list = []
        self._stop_unsub = None
        self._busy = False
        self._pending_tick = False
        self._op_lock = asyncio.Lock()
        self._unloading = False
        self._error_count = 0                       # brake/release errors in a row (backoff)
        self._pause_until = None                    # no write attempt before this time
        self.reset_info: Optional[dict[str, str]] = None   # last reset: time and how (manual/auto)

    @property
    def lang(self) -> str:
        """Language for messages (follows the Home Assistant system language)."""
        return language_of(self.hass)

    # ---------------------------------------------------------- life cycle
    async def async_setup(self) -> None:
        """Load the stored state and start the one-minute tick."""
        data = await self._store.async_load() or {}
        # Automatic self-repair: broken parts of the learning state are reset, not fatal.
        data, dropped = sanitize_store(data, dt_util.now())
        if dropped:
            _LOGGER.warning("Solar shift: stored learning state partly broken, reset: %s", ", ".join(dropped))
            self.reset_info = {"at": dt_util.now().isoformat(timespec="seconds"), "how": "auto"}
        else:
            self.reset_info = data.get("reset_info")
        # Restore settings (unknown keys are ignored).
        for k, v in (data.get("settings") or {}).items():
            if k not in SETTINGS:
                continue
            # Stored values are checked again (a damaged or edited store must not bypass the limits).
            if k in LIMITS:
                try:
                    v = float(v)
                except (TypeError, ValueError):
                    continue
                if not math.isfinite(v):
                    continue
                v = max(LIMITS[k][0], min(LIMITS[k][1], v))
            elif k == "mode" and v not in MODES:
                continue
            elif k == "active":
                v = bool(v)
            self.settings[k] = v
        self.offset_min = int(data.get("offset_min", 0))
        self.history = list(data.get("history") or [])[-14:]
        saved = _num(data.get("saved_limit"))
        self.saved_limit = saved if saved is not None and 0 <= saved <= 110 else None
        self.pending = list(data.get("pending") or [])
        if data.get("state"):
            self.state = DayState(**data["state"])
        # Tick every minute and restore the limit when Home Assistant stops.
        self._unsubs.append(async_track_time_interval(self.hass, self._async_tick, timedelta(seconds=60)))
        self._stop_unsub = self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._async_on_stop)
        self.hass.async_create_task(self._async_tick())

    async def _async_wait_idle(self) -> bool:
        """Wait for a running tick (at most 60 s); True if the operation lock is now held."""
        try:
            await asyncio.wait_for(self._op_lock.acquire(), timeout=60)
            return True
        except asyncio.TimeoutError:
            _LOGGER.warning("Solar shift: running step did not finish within 60 s; releasing anyway")
            return False

    async def _async_on_stop(self, _event) -> None:
        """Home Assistant stops: wait for a running step, then give the battery its full charge power back."""
        self._stop_unsub = None
        self._unloading = True
        held = await self._async_wait_idle()
        try:
            if self.braking:
                await self._async_release_limit("stop", force=True)
        finally:
            if held:
                self._op_lock.release()

    async def async_unload(self) -> None:
        """Integration unloads: stop the tick, wait for a running one, then release the brake."""
        self._unloading = True
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._stop_unsub:
            self._stop_unsub()
            self._stop_unsub = None
        held = await self._async_wait_idle()
        try:
            if self.braking:
                await self._async_release_limit("unload", force=True)
        finally:
            if held:
                self._op_lock.release()

    # ---------------------------------------------------------- activity log
    def _log(self, kind: str, *parts: Any, **data: Any) -> None:
        """Record a decision in the activity log (no-op if the log is missing)."""
        try:
            log = activity_for(self.hass, self.entry.entry_id)
            if log is not None:
                log.add(SRC_SHIFT, kind, *parts, **data)
        except Exception:  # the log must never break a control step
            _LOGGER.debug("Activity event could not be recorded", exc_info=True)

    def _log_decision(self) -> None:
        """Record today's decision once (also across restarts; again after a reset)."""
        try:
            self._log_decision_once()
        except Exception:  # the log must never break a control step
            _LOGGER.debug("Activity decision could not be recorded", exc_info=True)

    def _log_decision_once(self) -> None:
        """Body of _log_decision: look for today's decision after the last reset."""
        st = self.state
        log = activity_for(self.hass, self.entry.entry_id)
        if log is None or st is None or not st.decided:
            return
        # Already recorded today (the state survives restarts, the log too); a reset starts over.
        for e in reversed(log.events):
            if e.get("src") != SRC_SHIFT:
                continue
            if e.get("kind") == "reset":
                break
            if e.get("kind") == "decision" and (e.get("data") or {}).get("day") == st.day:
                return
        info = self.balance.info if self.balance else {}
        log.add(SRC_SHIFT, "decision", st.reason, day=st.day, shift=st.shift, release_at=st.release_at,
                day_type=info.get("type"), surplus_kwh=info.get("surplus_kwh"), offset_min=st.offset_min)

    def _log_problem(self, now) -> None:
        """Record a problem once, after it has lasted 3 minutes (start-up effects stay out)."""
        try:
            key = self.error[0] if isinstance(self.error, list) and self.error else None
            if key != getattr(self, "_problem_key", None):
                self._problem_key, self._problem_since = key, now
            if key and key != getattr(self, "_logged_problem", None) and now - self._problem_since >= timedelta(minutes=3):
                self._log("problem", self.error)
                self._logged_problem = key
            if key is None:
                self._logged_problem = None
        except Exception:  # the log must never break a control step
            _LOGGER.debug("Activity problem could not be recorded", exc_info=True)

    async def async_reset(self, how: str = "manual") -> None:
        """Reset the learned state (offset, history, today's decision) and decide again.

        The charge power limit is restored first if the brake is active, so the
        inverter is never left throttled.  Settings (mode, control, brake power …)
        are kept; the decision is taken again from the current daily balance.
        """
        _LOGGER.info("Solar shift: learning state reset (%s)", how)
        if self.braking:
            await self._async_release_limit("end")
        self.offset_min = 0
        self.history, self.pending = [], []
        self.state = None
        self.error = None
        self.reset_info = {"at": dt_util.now().isoformat(timespec="seconds"), "how": how}
        self._log("reset", how=how)
        await self._async_save()
        await self._async_tick()

    async def _async_save(self) -> None:
        """Persist everything needed to continue after a restart."""
        await self._store.async_save({
            "settings": self.settings, "offset_min": self.offset_min, "history": self.history,
            "saved_limit": self.saved_limit, "pending": self.pending, "reset_info": self.reset_info,
            "state": self.state.as_dict() if self.state else None,
        })

    @callback
    def async_add_listener(self, cb):
        """Register an entity callback; returns the function that removes it."""
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        """Tell all entities to write their state."""
        for cb in list(self._listeners):
            cb()

    @property
    def braking(self) -> bool:
        """True while the reduced limit is written to the inverter."""
        return self.saved_limit is not None

    @property
    def write_allowed(self) -> bool:
        """True if writing is enabled in the integration options."""
        return bool(getattr(self.hub, "write_enabled", False))

    async def async_set(self, key: str, value: Any) -> None:
        """Change one setting from an entity or the card.

        Args:
            key: a key of SETTINGS; numbers are clamped to LIMITS.
            value: the new value (mode: off/auto).

        Raises:
            ValueError: unknown mode.
            PermissionError: control switched on while writing is disabled (tagged for translation).
        """
        # Validate and clamp the new value.
        if key == "mode" and value not in MODES:
            raise ValueError(value)
        if key in LIMITS:
            lo, hi = LIMITS[key]
            fv = float(value)
            # NaN passes Home Assistant's range check and would become the maximum.
            if not math.isfinite(fv):
                raise tagged(ValueError, self.lang, "value_not_finite", name=key)
            value = max(lo, min(hi, fv))
        if key == "active":
            value = bool(value)
            if value and not self.write_allowed:
                raise tagged(PermissionError, self.lang, "write_disabled")
            self.error = None
        self.settings[key] = value
        # Switching off during the brake counts as today's release (no new brake today).
        turned_off = (key == "mode" and value == "off") or (key == "active" and not value)
        st = self.state
        if turned_off and st and st.shift and not st.released_at:
            st.released_at = dt_util.now().isoformat()
            st.release_reason = "mode_off" if key == "mode" else "control_off"
        if turned_off:
            # The user's switch-off is tried at once, even during an error pause;
            # later attempts follow the normal backoff again.
            self._error_count, self._pause_until = 0, None
        await self._async_save()
        await self._async_tick()

    # ---------------------------------------------------------- measurements
    def _capacity(self) -> Optional[float]:
        """Battery capacity in kWh from voltage × Ah, else the configured value."""
        data = self.hub.data or {}
        volt, amp_hours = _num(data.get("battery_1_voltage")), _num(data.get("battery_capacity_ah"))
        if volt and amp_hours:
            return round(volt * amp_hours / 1000.0, 1)
        return _num(self.entry.data.get(CONF_BATTERY_NOMINAL_CAPACITY_KWH, DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH))

    def _rated_w(self) -> float:
        """Inverter rated power in W (register, else configured value)."""
        rated = _num((self.hub.data or {}).get("power_rated"))
        if rated and rated > 500:
            return rated
        return (_num(self.entry.data.get(CONF_INVERTER_NOMINAL_POWER_KW, DEFAULT_INVERTER_NOMINAL_POWER_KW)) or 6.0) * 1000

    def _max_charge_kw(self) -> float:
        """Maximum charging power: BMS current limit × voltage, capped at rated power."""
        data = self.hub.data or {}
        amps, volt = _num(data.get("bms_charge_curr_limit")), _num(data.get("battery_1_voltage"))
        if amps and volt and amps * volt > 500:
            return min(self._rated_w(), amps * volt) / 1000.0
        return self._rated_w() / 1000.0

    def _export_w(self) -> float:
        """Current feed-in power in W (0 while importing)."""
        data = self.hub.data or {}
        power = _num(data.get("gridpower")) or 0.0
        # gridflow 1 = power flows into the grid.
        return abs(power) if data.get("gridflow") == 1 else 0.0

    def _pv_window(self):
        """Average PV start and end of the last 7 days at home."""
        days = [x for x in (self.balance.days if self.balance else []) if not x.absent][-7:]
        return mean_time([x.pv_start for x in days]), mean_time([x.pv_end for x in days])

    # ---------------------------------------------------------- tick
    async def _async_tick_body(self) -> None:
        """Close the old day, learn, decide, write (runs under the operation lock)."""
        now = dt_util.now()
        # A new day: move yesterday to the learning queue.
        if self.state and self.state.day != now.date().isoformat():
            self._close_day()
        if self.pending:
            self._learn_pending(now.date())
        # Collect the inputs and run the pure logic.
        data = self.hub.data or {}
        pv_kw = _num(self.entry.data.get(CONF_PV_NOMINAL_POWER_KW, DEFAULT_PV_NOMINAL_POWER_KW)) or 8.0
        start, end = self._pv_window()
        gc = self.gridcharge
        self.result = step(ShiftInput(
            now=now, mode=self.settings["mode"], balance=(self.balance.info if self.balance else {}),
            pv_start=start, pv_end=end, soc=_num(data.get("battery_1_soc") or data.get("batterypercent")),
            capacity_kwh=self._capacity(), max_charge_kw=self._max_charge_kw(),
            pv_w=_num(data.get("totalpvpower")) or 0.0, export_w=self._export_w(),
            export_limit_w=pv_kw * 1000 * float(self.settings["export_limit_pct"]) / 100.0,
            latest_release=float(self.settings["latest_release"]), offset_min=self.offset_min,
            grid_charging=bool(gc and gc.result.charging_now and gc.settings.get("active")),
            lang=self.lang,
        ), self.state)
        self.state = self.result.state
        self._log_decision()
        # Write the brake or release it, then persist.
        await self._async_apply()
        await self._async_save()
        self._log_problem(now)

    async def _async_tick(self, *_: Any) -> None:
        """One step: close the old day, learn, decide, write."""
        # Never run two ticks at the same time; a tick asked for meanwhile (e.g. a changed setting) runs right after.
        if self._busy:
            self._pending_tick = True
            return
        if self._unloading:
            return
        self._busy = True
        self._pending_tick = False
        try:
            # Ticks, the unload and the stop handler never overlap (they wait for a running tick).
            async with self._op_lock:
                if not self._unloading:
                    await self._async_tick_body()
        finally:
            self._busy = False
            self._notify()
        if self._pending_tick:
            self._pending_tick = False
            self.hass.async_create_task(self._async_tick())

    def _close_day(self) -> None:
        """Finish the previous day; it is learned from once its daily balance exists."""
        st = self.state
        self.pending.append({"day": st.day, "shift": st.shift, "braked": st.braked, "release_at": st.release_at,
                             "released_at": st.released_at, "release_reason": st.release_reason})
        # Keep at most three days waiting.
        self.pending = self.pending[-3:]
        self.state = None

    def _learn_pending(self, today) -> None:
        """Adapt the offset for finished days whose balance is now available."""
        keep = []
        for item in self.pending:
            match = next((x for x in (self.balance.days if self.balance else []) if x.day == item["day"]), None)
            age = (today - dt_util.parse_date(item["day"])).days
            # Wait up to two days for the balance.
            if match is None and age <= 2:
                keep.append(item)
                continue
            # Only braked days that were released by time teach anything.
            reason = item.get("release_reason")
            if match is None:
                learning = {"key": "learn_no_balance"}
            elif not item["braked"]:
                learning = {"key": "learn_not_braked"}
            elif reason not in (None, REASON_TIME, "Freigabezeit erreicht"):
                learning = {"key": "learn_early", "reason": reason}
            else:
                self.offset_min, key = adapt_offset(self.offset_min, True, match.full_time, match.pv_end)
                learning = {"key": key}
            self.history.append({**item, "full_time": match.full_time if match else None,
                                 "offset_after": self.offset_min, "learning": learning})
            try:
                self._log("learn", msg(learning["key"], reason=reason_part(learning.get("reason"))),
                          day=item["day"], offset_min=self.offset_min, full_time=match.full_time if match else None)
            except Exception:  # the log must never break learning
                _LOGGER.debug("Activity event could not be recorded", exc_info=True)
        self.pending = keep
        self.history = self.history[-14:]

    def _brake_pct(self) -> float:
        """Brake power as a percentage of the rated power (value for 0x364D)."""
        return round(min(100.0, max(1.0, float(self.settings["brake_kw"]) * 1000 / self._rated_w() * 100)), 1)

    async def _async_apply(self) -> None:
        """Bring the inverter in line with the result of the last step."""
        st = self.result.state
        # Shortly after start the learned model may still be missing: keep the current state.
        if self.result.status == "no_data" and self.braking:
            return
        want = bool(self.result.want_brake and self.settings["active"] and self.settings["mode"] == "auto"
                    and not (st and st.skip))
        if want and (not self.braking or self._applied_pct != self._brake_pct()):
            await self._async_brake()
        elif not want and self.braking:
            reason = (st.release_reason if st else None) or "end"
            # Switched off by the user: release even during an error pause.
            await self._async_release_limit(reason)

    def _paused(self) -> bool:
        """True while the controller waits after write errors (5 min, doubling up to 2 h)."""
        return self._pause_until is not None and dt_util.utcnow() < self._pause_until

    def _note_error(self) -> None:
        """Count a write error and set the next attempt time."""
        self._error_count += 1
        minutes = min(5 * 2 ** (self._error_count - 1), 120)
        self._pause_until = dt_util.utcnow() + timedelta(minutes=minutes)

    async def _async_brake(self) -> None:
        """Save the current limit (once) and write the brake power."""
        if not self.write_allowed:
            self.error = msg("write_disabled")
            return
        if self._paused():
            return
        pct = self._brake_pct()
        st = self.result.state
        try:
            if self.saved_limit is None:
                # Read the limit fresh; if it is already lower, no brake is needed today.
                fresh = await self.hub.async_read_values([LIMIT_KEY])
                current = _num(fresh.get(LIMIT_KEY))
                if current is not None and current <= pct:
                    if st:
                        st.skip = True
                    self.error = msg("sh_limit_low", pct=f"{current:.0f}")
                    return
                # Save before writing so a crash can still restore it.
                self.saved_limit = current if current is not None else 110.0
                await self._async_save()
            # Remember the value before sending: if the answer is lost, the inverter may hold it anyway.
            self._attempted_pct = pct
            await self.hub.async_write_value(LIMIT_KEY, pct)
            # Activity log: the brake starts (or its power changes), with today's decision.
            try:
                self._log("brake" if self._applied_pct is None else "change", st.reason if st else None,
                          pct=pct, kw=float(self.settings["brake_kw"]), saved_pct=self.saved_limit,
                          release_at=st.release_at if st else None)
            except Exception:  # the log must never break the brake
                _LOGGER.debug("Activity event could not be recorded", exc_info=True)
            self._applied_pct = pct
            if st:
                st.braked = True
            self.error = None
            self._error_count, self._pause_until = 0, None
            _LOGGER.info("Solar shift: charge power limit %s %% (before %s %%)", pct, self.saved_limit)
        except Exception as err:
            self.error = msg("sh_brake_failed", error=str(err))
            self._note_error()
            _LOGGER.warning("Solar shift: %s (next attempt in %s min at the earliest)", err,
                            min(5 * 2 ** (self._error_count - 1), 120))

    async def _async_release_limit(self, reason: Optional[str], force: bool = False) -> None:
        """Write back the saved limit, unless someone else changed the limit meanwhile.

        Args:
            reason: why the brake ends (activity log).
            force: stop/unload – ignore the error pause.
        """
        if self.saved_limit is None:
            return
        if not self.write_allowed:
            self.error = msg("sh_still_limited", pct=f"{self.saved_limit:.0f}")
            return
        if self._paused() and not force:
            return
        try:
            # Read the limit fresh: if it no longer holds our brake value, the user or another
            # system changed it – keep their value and forget ours.
            if self._applied_pct is not None or self._attempted_pct is not None:
                fresh = await self.hub.async_read_values([LIMIT_KEY])
                current = _num(fresh.get(LIMIT_KEY))
                ours = [v for v in (self._applied_pct, self._attempted_pct) if v is not None]
                if current is not None and all(abs(current - v) > 0.6 for v in ours):
                    _LOGGER.info("Solar shift: limit changed elsewhere to %s %%; not restoring %s %%",
                                 current, self.saved_limit)
                    self._log("override", msg("sh_override", pct=f"{current:.0f}"), pct=current)
                    self.saved_limit = None
                    self._applied_pct = None
                    self._attempted_pct = None
                    await self._async_save()
                    return
            await self.hub.async_write_value(LIMIT_KEY, self.saved_limit, restore=True)
            _LOGGER.info("Solar shift: charge power limit back to %s %% (%s)", self.saved_limit, reason)
            try:
                self._log("release", reason_part(reason), reason=reason, pct=self.saved_limit)
            except Exception:  # the log must never break the release
                _LOGGER.debug("Activity event could not be recorded", exc_info=True)
            self.saved_limit = None
            self._applied_pct = None
            self._attempted_pct = None
            self._error_count, self._pause_until = 0, None
            await self._async_save()
        except Exception as err:
            self.error = msg("sh_restore_failed", error=str(err))
            self._note_error()
            _LOGGER.warning("Solar shift: %s", err)

    # ---------------------------------------------------------- display
    def _history_view(self) -> list[dict[str, Any]]:
        """Last 7 days with translated texts for the card."""
        lang = self.lang
        out = []
        for item in self.history[-7:]:
            entry = dict(item)
            learning = item.get("learning")
            # New entries store a text key; entries of older versions store plain text.
            if isinstance(learning, dict):
                part = msg(learning["key"], reason=reason_part(learning.get("reason")))
                entry["learning"] = render(lang, part)
                entry["learning_texts"] = render_all(part)
            entry["release_reason"] = reason_text(lang, item.get("release_reason"))
            entry["release_reason_texts"] = render_all(reason_part(item.get("release_reason")))
            out.append(entry)
        return out

    def attributes(self) -> dict[str, Any]:
        """State attributes read by the shift card."""
        res, st = self.result, self.result.state
        window = res.window
        return {
            "ampere_shift": True,
            "mode": self.settings["mode"], "active": self.settings["active"], "write_allowed": self.write_allowed,
            # Texts in the system language plus all languages for the card (viewer's language).
            "message": render(self.lang, *res.parts) or res.message, "messages": render_all(*res.parts),
            "error": render(self.lang, self.error) if self.error else None,
            "errors": render_all(self.error) if self.error else None, "braking": self.braking,
            "pv_start": window[0].isoformat() if window else None, "pv_end": window[1].isoformat() if window else None,
            "release_at": res.release_at.isoformat() if res.release_at else None,
            "released_at": st.released_at if st else None,
            "release_reason": reason_text(self.lang, st.release_reason) if st else None,
            "release_reasons": render_all(reason_part(st.release_reason)) if st and st.release_reason else None,
            "shift_today": st.shift if st else None, "decided": st.decided if st else None,
            "offset_min": self.offset_min, "brake_kw": self.settings["brake_kw"],
            "latest_release": self.settings["latest_release"], "export_limit_pct": self.settings["export_limit_pct"],
            "checks": res.checks, "history": self._history_view(),
            "day_type": (self.balance.info.get("type") if self.balance else None),
            "reset_info": self.reset_info,
            "learning": [learning_item("shift_offset", min(self._learned_days(), SHIFT_DAYS), SHIFT_DAYS)],
        }

    def _learned_days(self) -> int:
        """Days the release offset has learned from (a balance existed and the day was judged)."""
        n = 0
        for h in self.history:
            key = (h.get("learning") or {}).get("key") if isinstance(h.get("learning"), dict) else None
            if key and key not in ("learn_no_balance",):
                n += 1
        return n


# ---------------------------------------------------------------- entities
class _Base:
    """Common parts of all shift entities (names come from the translation files)."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def _init(self, ctl, entry_id, device_info, key, icon) -> None:
        """Set unique id, translation key, device and icon."""
        self.ctl = ctl
        self._attr_translation_key = f"shift_{key}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_shift_{key}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the controller changes."""
        self.async_on_remove(self.ctl.async_add_listener(self.async_write_ha_state))

    async def _set(self, key, value) -> None:
        """Forward a change to the controller; report problems to the user."""
        await async_check_user(self)
        try:
            await self.ctl.async_set(key, value)
        except PermissionError as err:
            raise ha_error(err) from err
        except ValueError as err:
            raise ha_error(tagged(ValueError, language_of(self.hass), "invalid_value", error=err)) from err


class ShiftModeSelect(_Base, SelectEntity):
    """Mode: off or automatic."""

    _attr_options = list(MODES)

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        self._init(ctl, entry_id, device_info, "mode", "mdi:sun-clock")

    @property
    def current_option(self) -> str:
        """Current mode key."""
        mode = self.ctl.settings["mode"]
        return mode if mode in MODES else "off"

    async def async_select_option(self, option: str) -> None:
        """Set the mode (option keys; Home Assistant shows them translated)."""
        await self._set("mode", option)


class ShiftActiveSwitch(_Base, SwitchEntity):
    """Allows the controller to write the brake."""

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        self._init(ctl, entry_id, device_info, "active", "mdi:shield-sun")

    @property
    def is_on(self) -> bool:
        """True while the setting is on."""
        return bool(self.ctl.settings["active"])

    async def async_turn_on(self, **kw) -> None:
        """Switch on (the controller checks whether writing is allowed)."""
        await self._set("active", True)

    async def async_turn_off(self, **kw) -> None:
        """Switch off."""
        await self._set("active", False)


class ShiftNumber(_Base, NumberEntity):
    """One numeric setting (brake power, latest release, feed-in limit)."""

    _attr_mode = NumberMode.SLIDER

    def __init__(self, ctl, entry_id, platform_name, device_info, spec) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        key, unit, lo, hi, stp, icon = spec
        self._init(ctl, entry_id, device_info, key, icon)
        self._key = key
        self._attr_native_unit_of_measurement = unit
        self._attr_native_min_value, self._attr_native_max_value, self._attr_native_step = lo, hi, stp

    @property
    def native_value(self) -> float:
        """Current value shown by Home Assistant."""
        return float(self.ctl.settings[self._key])

    async def async_set_native_value(self, value: float) -> None:
        """Pass the new value to the controller (clamped there)."""
        await self._set(self._key, value)


class ShiftSensor(_Base, SensorEntity):
    """State: off | no_data | waiting_pv | not_today | braking | released | done."""

    _unrecorded_attributes = frozenset({"history", "checks", "message", "messages", "errors", "entities",
                                       "release_reasons"})

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        self._init(ctl, entry_id, device_info, "status", "mdi:sun-clock-outline")
        self._entry_id = entry_id

    @property
    def native_value(self) -> str:
        """Current value shown by Home Assistant."""
        return self.ctl.result.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Controller attributes plus the entity ids the card needs."""
        attrs = self.ctl.attributes()
        if self.hass is not None:
            reg = er.async_get(self.hass)
            ids = {}
            for key, domain in (("mode", "select"), ("active", "switch"), ("reset", "button"),
                                *((n[0], "number") for n in NUMBERS)):
                eid = reg.async_get_entity_id(domain, DOMAIN, f"{DOMAIN}_{self._entry_id}_shift_{key}")
                if eid:
                    ids[key] = eid
            attrs["entities"] = ids
        return attrs
