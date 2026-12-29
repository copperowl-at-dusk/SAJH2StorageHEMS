"""Daily balance learning model inside Home Assistant (part 2a).

Reads the long-term statistics of the existing energy sensors (Home Assistant
recorder) every hour and builds the daily balances from them.  The past weeks
are therefore available right at the first start; no own storage is needed.
Nothing is written to the inverter.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, UnitOfEnergy
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_state_change_event, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .balance import (EXTRA_LIMITS, EXTRA_PRIOR, MAX_KWH_PER_HOUR, DayBalance, Hour, daily_balances, extra_factor,
                      in_periods, stored_days_valid, summary)
from .const import DOMAIN
from .soc_forecast import Profile, hourly_profile
from .i18n import language_of, msg, render, render_all, t

_LOGGER = logging.getLogger(__name__)

# Field → key of the proven energy sensors (total counters, total_increasing).
SOURCES = {
    "pv": "totalpvgeneration",
    "imp": "totalgridimportenergy",
    "exp": "totalgridexportenergy",
    "chg": "totalchargebattery",
    "dis": "totaldischargebattery",
}
# State of charge sensors, first one found is used.
SOC_KEYS = ("batterypercent", "battery_1_soc")
# How many days of statistics are read.
DAYS_BACK = 29
# Retry a failed or empty evaluation this often instead of waiting for the next hour.
RETRY = timedelta(minutes=5)


class BalanceModel:
    """Daily balances of the last weeks plus the absence calendar."""

    def __init__(self, hass: HomeAssistant, entry_id: str, calendar: Optional[str] = None,
                 extra_calendar: Optional[str] = None) -> None:
        """Keep references; data is read in async_refresh."""
        self.hass = hass
        self.entry_id = entry_id
        self.calendar = calendar or None
        self.extra_calendar = extra_calendar or None
        self.absences: list[tuple[datetime, datetime]] = []
        self.extras: list[tuple[datetime, datetime]] = []   # periods of higher demand
        self.extra_factor: float = EXTRA_PRIOR               # learned consumption factor in those periods
        self.extra_hours: float = 0.0                        # observed hours behind the factor
        self.extra_events: int = 0                           # observed periods behind the factor
        self.calendar_error: Optional[list] = None
        self.days: list[DayBalance] = []
        self.info: dict[str, Any] = summary([])
        self.error: Optional[list] = None   # problem as language-neutral message part
        self.updated: Optional[datetime] = None
        self.sources: dict[str, str] = {}
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list = []
        # Last result, so a restart shows the learned days at once (no new learning phase).
        self._store = Store(hass, 1, f"{DOMAIN}.balance.{entry_id}")
        self.relearned: Optional[dict[str, str]] = None   # last re-learn: time and how (manual/auto)
        self.profile: Optional[Profile] = None   # consumption/PV per hour of day (predictive charging)
        self._retry_unsub = None

    def learning(self) -> list[dict[str, Any]]:
        """Progress of the day type, the consumption profile and the PV profile."""
        from . import learning as L

        p = self.profile
        home = p.days if p else 0
        items = [L.item("day_type", min(self.info.get("window_days") or 0, L.DAY_TYPE_DAYS), L.DAY_TYPE_DAYS),
                 L.item("load_profile", min(home, L.LOAD_PROFILE_DAYS), L.LOAD_PROFILE_DAYS),
                 L.item("pv_profile", min(home + (p.absent_days if p else 0), L.PV_PROFILE_DAYS), L.PV_PROFILE_DAYS)]
        if self.extra_calendar:
            items.append(L.item("extra_demand", min(self.extra_hours, L.EXTRA_HOURS), L.EXTRA_HOURS, "h"))
        return items

    def load_at(self, moment: datetime) -> tuple[bool, float]:
        """Calendar at a moment for the forecast: (absent, factor on consumption)."""
        absent = in_periods(moment, self.absences) if self.calendar else False
        factor = self.extra_factor if self.extra_calendar and in_periods(moment, self.extras) else 1.0
        return absent, factor

    @property
    def lang(self) -> str:
        """Language for messages (follows the Home Assistant system language)."""
        return language_of(self.hass)

    async def async_setup(self) -> None:
        """Restore the last result, then start the hourly refresh (and one shortly after start)."""
        await self._async_restore()
        if self.calendar:
            # Update "absent now" as soon as the calendar changes.
            self._unsubs.append(async_track_state_change_event(
                self.hass, [self.calendar], lambda _e: self._notify()))
        if self.extra_calendar:
            # A new or changed higher-demand event is read again soon (not only at the full hour).
            async def _changed(_e) -> None:
                """Calendar changed: read the events again."""
                await self._async_reload_calendars()
            self._unsubs.append(async_track_state_change_event(self.hass, [self.extra_calendar], _changed))
        # Every hour shortly after the full hour, when the statistics are written.
        self._unsubs.append(async_track_time_change(self.hass, self._async_refresh_cb, minute=7, second=0))
        # Once one minute after Home Assistant has started.
        if self.hass.state is CoreState.running:
            self._unsubs.append(async_call_later(self.hass, 60, self._async_refresh_cb))
        else:
            @callback
            def _started(_event) -> None:
                """Home Assistant has started: refresh one minute later."""
                self._unsubs.append(async_call_later(self.hass, 60, self._async_refresh_cb))

            self._unsubs.append(self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _started))

    async def _async_restore(self) -> None:
        """Load the days stored by the last refresh.

        Automatic self-repair: stored data that cannot be read or fails the
        plausibility check is dropped and the model learns again from the
        statistics right away (instead of waiting a minute).
        """
        try:
            stored = await self._store.async_load() or {}
            days = [DayBalance(**d) for d in stored.get("days") or []]
            self.relearned = stored.get("relearned")
            # Consumption profile for predictive grid charging (optional in older stores).
            self.profile = Profile.from_dict(stored.get("profile")) if stored.get("profile") else None
            extra = stored.get("extra") or {}
            factor = float(extra.get("factor", EXTRA_PRIOR))
            if EXTRA_LIMITS[0] <= factor <= EXTRA_LIMITS[1]:
                self.extra_factor = factor
                self.extra_hours = max(0.0, float(extra.get("hours") or 0.0))
                self.extra_events = max(0, int(extra.get("events") or 0))
            if not stored_days_valid(days, dt_util.now().date()):
                raise ValueError("implausible stored days")
        except Exception as err:  # noqa: BLE001 - any broken store means: learn again
            _LOGGER.warning("Stored daily balance is broken (%s) – learning again from the statistics", err)
            await self._store.async_remove()
            self._mark_relearned("auto")
            self.hass.async_create_task(self.async_refresh())
            return
        if days:
            self.days = days
            self.info = summary(days)
            self.updated = dt_util.parse_datetime(stored.get("updated") or "")
            self._notify()

    async def _async_persist(self) -> None:
        """Store the current days for the next start."""
        await self._store.async_save({
            "days": [d.as_dict() for d in self.days],
            "updated": self.updated.isoformat() if self.updated else None,
            "relearned": self.relearned,
            "profile": self.profile.as_dict() if self.profile else None,
            "extra": {"factor": self.extra_factor, "hours": self.extra_hours, "events": self.extra_events},
        })

    def _mark_relearned(self, how: str) -> None:
        """Remember when and how the model was re-learned (shown in the card)."""
        # Activity log (imported here: activity.py imports nothing from this module).
        from .activity import SRC_SYSTEM, activity_for

        log = activity_for(self.hass, self.entry_id)
        if log is not None:
            log.add(SRC_SYSTEM, "relearn", how=how)
        self.relearned = {"at": dt_util.now().isoformat(timespec="seconds"), "how": how}

    async def async_relearn(self, how: str = "manual") -> None:
        """Forget all learned days and evaluate the statistics again (reset button)."""
        _LOGGER.info("Daily balance: re-learning from the statistics (%s)", how)
        self.days, self.info, self.error, self.updated = [], summary([]), None, None
        self.profile = None
        self.extra_factor, self.extra_hours, self.extra_events = EXTRA_PRIOR, 0.0, 0
        self._mark_relearned(how)
        await self._store.async_remove()
        self._notify()
        await self.async_refresh()

    def _schedule_retry(self) -> None:
        """Try again in RETRY after a failed or empty evaluation (automatic self-repair)."""
        if self._retry_unsub is None:
            async def _retry(_now) -> None:
                """Timer fired: evaluate again."""
                self._retry_unsub = None
                await self.async_refresh()
            self._retry_unsub = async_call_later(self.hass, RETRY, _retry)

    def async_unload(self) -> None:
        """Remove all timers and listeners (already fired ones raise ValueError)."""
        if self._retry_unsub:
            self._retry_unsub()
            self._retry_unsub = None
        for unsub in self._unsubs:
            try:
                unsub()
            except ValueError:
                pass
        self._unsubs.clear()

    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        """Register an entity callback; returns the function that removes it."""
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    async def _async_refresh_cb(self, *_: Any) -> None:
        """Timer callback."""
        await self.async_refresh()

    def _entity_ids(self) -> dict[str, str]:
        """Entity ids of the source sensors, found through their unique ids."""
        reg = er.async_get(self.hass)
        ids: dict[str, str] = {}
        # Energy counters.
        for field, key in SOURCES.items():
            eid = reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_{self.entry_id}_{key}")
            if eid:
                ids[field] = eid
        # State of charge: main sensor or register sensor.
        for key in SOC_KEYS:
            for uid in (f"{DOMAIN}_{self.entry_id}_{key}", f"{DOMAIN}_{self.entry_id}_reg_{key}"):
                eid = reg.async_get_entity_id("sensor", DOMAIN, uid)
                if eid:
                    ids["soc"] = eid
                    break
            if "soc" in ids:
                break
        return ids

    async def async_refresh(self) -> None:
        """Read the statistics and rebuild all daily balances."""
        # The recorder is optional in theory; without it there is nothing to learn from.
        try:
            from homeassistant.components.recorder.statistics import statistics_during_period
            from homeassistant.helpers.recorder import get_instance
        except ImportError:
            self.error = msg("bl_no_recorder")
            self._notify()
            return
        # All energy counters are required.
        ids = self._entity_ids()
        self.sources = ids
        missing = [f for f in SOURCES if f not in ids]
        if missing:
            self.error = msg("bl_missing_sensors", keys=", ".join(SOURCES[f] for f in missing))
            self._notify()
            return
        # Hourly change (energy) and maximum (state of charge) since DAYS_BACK days.
        now = dt_util.now()
        start = dt_util.start_of_local_day(now) - timedelta(days=DAYS_BACK)
        try:
            stats = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period, self.hass, dt_util.as_utc(start), None,
                set(ids.values()), "hour", None, {"change", "max"},
            )
        except Exception as err:  # the learning model must never break the integration
            self.error = msg("bl_stats_failed", error=str(err))
            _LOGGER.debug("statistics_during_period failed", exc_info=True)
            self._schedule_retry()
            self._notify()
            return

        # Merge the rows of all sensors into one record per hour.
        hours: dict[float, Hour] = {}
        for field, eid in ids.items():
            for row in stats.get(eid, []):
                ts = row.get("start")
                if ts is None:
                    continue
                hour = hours.get(ts)
                if hour is None:
                    hour = hours[ts] = Hour(start=dt_util.as_local(dt_util.utc_from_timestamp(float(ts))))
                if field == "soc":
                    hour.soc_max = row.get("max")
                else:
                    value = row.get("change")
                    if value is None:
                        continue
                    hour.has_energy = True
                    if value < 0 or value > MAX_KWH_PER_HOUR:
                        hour.bad = True          # counter jump / misreading: do not use this day
                    else:
                        setattr(hour, field, float(value))
        # Absences and higher-demand periods from the past weeks up to two weeks ahead.
        await self._async_load_absences(start, now + timedelta(days=14))
        # Build the days and the summary.
        days = daily_balances(list(hours.values()), now.date(), self.absences, self.extras)
        if not days and self.days:
            # Statistics not ready yet (e.g. right after a restart): keep the stored days.
            _LOGGER.debug("Daily balance: no days in the statistics yet, keeping %s stored days", len(self.days))
            self._schedule_retry()
            self._notify()
            return
        self.days = days
        self.info = summary(self.days)
        # Hourly consumption and PV profile for predictive grid charging.
        profile = hourly_profile(list(hours.values()), now.date(), {d.day for d in days if d.absent},
                                 {d.day for d in days if d.extra})
        # No profile (e.g. too few days at home): target charging applies, no stale profile.
        self.profile = profile
        # How much more the house uses in higher-demand periods (against the normal profile).
        if self.extra_calendar and profile is not None:
            self.extra_factor, self.extra_hours, self.extra_events = extra_factor(
                list(hours.values()), profile.load, self.extras, now)
        self.error = None if self.days else msg("bl_no_days")
        if not self.days:
            self._schedule_retry()
        self.updated = now
        await self._async_persist()
        self._notify()

    async def _async_load_absences(self, start: datetime, end: datetime) -> None:
        """Events of the absence and the higher-demand calendar (action calendar.get_events)."""
        self.calendar_error = None
        self._calendar_span = (start, end)
        self.absences = await self._async_events(self.calendar, start, end)
        self.extras = await self._async_events(self.extra_calendar, start, end)

    async def _async_reload_calendars(self) -> None:
        """Read the calendars again for the last span (after a change) and update the forecast."""
        span = getattr(self, "_calendar_span", None)
        if span is None:
            return
        await self._async_load_absences(span[0], max(span[1], dt_util.now() + timedelta(days=14)))
        self._notify()

    async def _async_events(self, calendar: Optional[str], start: datetime, end: datetime
                            ) -> list[tuple[datetime, datetime]]:
        """(start, end) of all events of one calendar; problems go to calendar_error."""
        out: list[tuple[datetime, datetime]] = []
        if not calendar:
            return out
        if self.hass.states.get(calendar) is None:
            self.calendar_error = msg("bl_calendar_missing", entity=calendar)
            return out
        try:
            resp = await self.hass.services.async_call(
                "calendar", "get_events",
                {"entity_id": calendar, "start_date_time": start.isoformat(), "end_date_time": end.isoformat()},
                blocking=True, return_response=True,
            )
        except Exception as err:
            self.calendar_error = msg("bl_calendar_failed", error=str(err))
            return out
        # Keep every event with a valid start and end (at most 500 per calendar).
        for event in ((resp or {}).get(calendar, {}).get("events", []) or [])[:500]:
            if not isinstance(event, dict):
                continue
            a, b = _parse_event_time(event.get("start")), _parse_event_time(event.get("end"))
            if a and b and b > a:
                out.append((a, b))
        return out

    def absent_now(self) -> Optional[bool]:
        """True while a calendar event is running (None without calendar)."""
        if not self.calendar:
            return None
        st = self.hass.states.get(self.calendar)
        return None if st is None else st.state == "on"

    def _notify(self) -> None:
        """Tell all sensors to write their state."""
        for cb in list(self._listeners):
            cb()


def _parse_event_time(value: Any) -> Optional[datetime]:
    """Event time: a date (all-day, local midnight) or a point in time."""
    if not value:
        return None
    text = str(value)
    # "YYYY-MM-DD" = all-day event.
    if len(text) == 10:
        day = dt_util.parse_date(text)
        return dt_util.start_of_local_day(day) if day else None
    moment = dt_util.parse_datetime(text)
    if moment is None:
        return None
    # Naive times are local times.
    return dt_util.as_local(moment) if moment.tzinfo else moment.replace(tzinfo=dt_util.get_default_time_zone())


class _BalanceSensor(SensorEntity):
    """Common parts of the balance sensors."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, model: BalanceModel, entry_id: str, platform_name: str, device_info: dict[str, Any],
                 suffix: str, icon: str) -> None:
        """Set unique id, translation key, device and icon."""
        self.model = model
        self._attr_translation_key = f"balance_{suffix}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_balance_{suffix}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the model changes."""
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))


class BalanceModelSensor(_BalanceSensor):
    """State: day type of the last 7 days (surplus | tight | deficit | dark | learning)."""

    _unrecorded_attributes = frozenset({"days", "errors", "calendar_errors", "entities"})

    def __init__(self, model, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        super().__init__(model, entry_id, platform_name, device_info, "model", "mdi:scale-balance")
        self._entry_id = entry_id

    @property
    def native_value(self) -> Optional[str]:
        """Day type, "learning" while there are no days."""
        if not self.model.days:
            return "learning"
        return self.model.info.get("type") or "learning"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Summary, errors, calendar state and all days for the card."""
        return {
            "ampere_balance": True,
            **self.model.info,
            # Problems in the system language plus all languages for the card.
            "error": render(self.model.lang, self.model.error) if self.model.error else None,
            "errors": render_all(self.model.error) if self.model.error else None,
            "updated": self.model.updated.isoformat(timespec="seconds") if self.model.updated else None,
            "source": t(self.model.lang, "bl_source"),
            "absence_calendar": self.model.calendar,
            "absent_now": self.model.absent_now(),
            "absences_known": len(self.model.absences),
            "extra_calendar": self.model.extra_calendar,
            "extra_now": in_periods(dt_util.now(), self.model.extras) if self.model.extra_calendar else None,
            "extras_known": len(self.model.extras),
            "extra_factor": self.model.extra_factor if self.model.extra_calendar else None,
            "extra_hours": self.model.extra_hours,
            "extra_events": self.model.extra_events,
            "relearned": self.model.relearned,
            "calendar_error": render(self.model.lang, self.model.calendar_error) if self.model.calendar_error else None,
            "calendar_errors": render_all(self.model.calendar_error) if self.model.calendar_error else None,
            "days": [d.as_dict() for d in self.model.days],
            "learning": self.model.learning(),
            # The re-learn button, so the card can offer it.
            "entities": {"relearn": er.async_get(self.hass).async_get_entity_id(
                "button", DOMAIN, f"{DOMAIN}_{self._entry_id}_balance_relearn")} if self.hass else {},
        }


class NightNeedSensor(_BalanceSensor):
    """Average energy needed from PV end to the next PV start (days at home)."""

    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT  # an average, not a counter (no device_class energy)
    _attr_suggested_display_precision = 1

    def __init__(self, model, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        super().__init__(model, entry_id, platform_name, device_info, "night", "mdi:weather-night")

    @property
    def native_value(self) -> Optional[float]:
        """Current value shown by Home Assistant."""
        return self.model.info.get("night_kwh")


class SurplusSensor(_BalanceSensor):
    """Average daily solar surplus (feed-in plus solar battery charging)."""

    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT  # an average, not a counter (no device_class energy)
    _attr_suggested_display_precision = 1

    def __init__(self, model, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        super().__init__(model, entry_id, platform_name, device_info, "surplus", "mdi:solar-power-variant-outline")

    @property
    def native_value(self) -> Optional[float]:
        """Current value shown by Home Assistant."""
        return self.model.info.get("surplus_kwh")
