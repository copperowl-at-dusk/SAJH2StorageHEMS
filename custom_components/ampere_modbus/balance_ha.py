"""Lernmodell Tagesbilanz in Home Assistant (Teil 2a).

Liest stündlich die Langzeitstatistik der vorhandenen Energiesensoren
(Recorder von Home Assistant) und bildet daraus die Tagesbilanzen. So stehen
beim ersten Start sofort die vergangenen Wochen zur Verfügung; eigener
Speicher ist nicht nötig. Es wird nichts an den Wechselrichter geschrieben.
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
from homeassistant.util import dt as dt_util

from .balance import MAX_KWH_PER_HOUR, DayBalance, Hour, daily_balances, summary
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# Feld → Schlüssel der bewährten Energiesensoren (Gesamtzähler, total_increasing)
SOURCES = {
    "pv": "totalpvgeneration",
    "imp": "totalgridimportenergy",
    "exp": "totalgridexportenergy",
    "chg": "totalchargebattery",
    "dis": "totaldischargebattery",
}
SOC_KEYS = ("batterypercent", "battery_1_soc")
DAYS_BACK = 29


class BalanceModel:
    def __init__(self, hass: HomeAssistant, entry_id: str, calendar: Optional[str] = None) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.calendar = calendar or None
        self.absences: list[tuple[datetime, datetime]] = []
        self.calendar_error: Optional[str] = None
        self.days: list[DayBalance] = []
        self.info: dict[str, Any] = summary([])
        self.error: Optional[str] = None
        self.updated: Optional[datetime] = None
        self.sources: dict[str, str] = {}
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list = []

    async def async_setup(self) -> None:
        if self.calendar:
            # Anzeige „jetzt abwesend“ sofort aktualisieren
            self._unsubs.append(async_track_state_change_event(
                self.hass, [self.calendar], lambda _e: self._notify()))
        # stündlich kurz nach voll, dazu einmal nach dem Start
        self._unsubs.append(async_track_time_change(self.hass, self._async_refresh_cb, minute=7, second=0))
        if self.hass.state is CoreState.running:
            self._unsubs.append(async_call_later(self.hass, 60, self._async_refresh_cb))
        else:
            @callback
            def _started(_event) -> None:
                self._unsubs.append(async_call_later(self.hass, 60, self._async_refresh_cb))

            self._unsubs.append(self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _started))

    def async_unload(self) -> None:
        for u in self._unsubs:
            try:
                u()
            except ValueError:
                pass
        self._unsubs.clear()

    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    async def _async_refresh_cb(self, *_: Any) -> None:
        await self.async_refresh()

    def _entity_ids(self) -> dict[str, str]:
        reg = er.async_get(self.hass)
        ids: dict[str, str] = {}
        for field, key in SOURCES.items():
            eid = reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_{self.entry_id}_{key}")
            if eid:
                ids[field] = eid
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
        try:
            from homeassistant.components.recorder.statistics import statistics_during_period
            from homeassistant.helpers.recorder import get_instance
        except ImportError:
            self.error = "Recorder nicht verfügbar – ohne Langzeitstatistik kann nicht gelernt werden."
            self._notify()
            return
        ids = self._entity_ids()
        self.sources = ids
        missing = [f for f in SOURCES if f not in ids]
        if missing:
            self.error = "Energiesensoren fehlen: " + ", ".join(SOURCES[f] for f in missing)
            self._notify()
            return
        now = dt_util.now()
        start = dt_util.start_of_local_day(now) - timedelta(days=DAYS_BACK)
        try:
            stats = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period, self.hass, dt_util.as_utc(start), None,
                set(ids.values()), "hour", None, {"change", "max"},
            )
        except Exception as err:  # Lernmodell darf die Integration nicht stören
            self.error = f"Statistik nicht lesbar: {err}"
            _LOGGER.debug("statistics_during_period failed", exc_info=True)
            self._notify()
            return

        hours: dict[float, Hour] = {}
        for field, eid in ids.items():
            for row in stats.get(eid, []):
                ts = row.get("start")
                if ts is None:
                    continue
                h = hours.get(ts)
                if h is None:
                    h = hours[ts] = Hour(start=dt_util.as_local(dt_util.utc_from_timestamp(float(ts))))
                if field == "soc":
                    h.soc_max = row.get("max")
                else:
                    v = row.get("change")
                    if v is None:
                        continue
                    h.has_energy = True
                    if v < 0 or v > MAX_KWH_PER_HOUR:
                        h.bad = True          # Zählersprung/Fehllesung: Tag nicht verwenden
                    else:
                        setattr(h, field, float(v))
        await self._async_load_absences(start, now + timedelta(days=14))
        self.days = daily_balances(list(hours.values()), now.date(), self.absences)
        self.info = summary(self.days)
        self.error = None if self.days else "Noch keine vollständigen Tage in der Statistik."
        self.updated = now
        self._notify()

    async def _async_load_absences(self, start: datetime, end: datetime) -> None:
        """Termine des Abwesenheitskalenders (Aktion calendar.get_events)."""
        self.absences, self.calendar_error = [], None
        if not self.calendar:
            return
        if self.hass.states.get(self.calendar) is None:
            self.calendar_error = f"Kalender {self.calendar} nicht gefunden."
            return
        try:
            resp = await self.hass.services.async_call(
                "calendar", "get_events",
                {"entity_id": self.calendar, "start_date_time": start.isoformat(), "end_date_time": end.isoformat()},
                blocking=True, return_response=True,
            )
        except Exception as err:
            self.calendar_error = f"Kalender nicht lesbar: {err}"
            return
        for ev in (resp or {}).get(self.calendar, {}).get("events", []):
            a, b = _parse_event_time(ev.get("start")), _parse_event_time(ev.get("end"))
            if a and b and b > a:
                self.absences.append((a, b))

    def absent_now(self) -> Optional[bool]:
        if not self.calendar:
            return None
        st = self.hass.states.get(self.calendar)
        return None if st is None else st.state == "on"

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()


def _parse_event_time(value: Any) -> Optional[datetime]:
    """Termin-Zeit: Datum (ganztägig, lokale Mitternacht) oder Zeitpunkt."""
    if not value:
        return None
    text = str(value)
    if len(text) == 10:
        d = dt_util.parse_date(text)
        return dt_util.start_of_local_day(d) if d else None
    t = dt_util.parse_datetime(text)
    if t is None:
        return None
    return dt_util.as_local(t) if t.tzinfo else t.replace(tzinfo=dt_util.get_default_time_zone())


class _BalanceSensor(SensorEntity):
    _attr_should_poll = False

    def __init__(self, model: BalanceModel, entry_id: str, platform_name: str, device_info: dict[str, Any],
                 suffix: str, name: str, icon: str) -> None:
        self.model = model
        self._attr_name = f"{platform_name} {name}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_balance_{suffix}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))


class BalanceModelSensor(_BalanceSensor):
    """Zustand: Tagestyp der letzten 7 Tage (surplus | tight | deficit | dark | learning)."""

    _unrecorded_attributes = frozenset({"days"})

    def __init__(self, model, entry_id, platform_name, device_info) -> None:
        super().__init__(model, entry_id, platform_name, device_info, "model", "Tagesbilanz", "mdi:scale-balance")

    @property
    def native_value(self) -> Optional[str]:
        if not self.model.days:
            return "learning"
        return self.model.info.get("type") or "learning"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "ampere_balance": True,
            **self.model.info,
            "error": self.model.error,
            "updated": self.model.updated.isoformat(timespec="seconds") if self.model.updated else None,
            "source": "Langzeitstatistik (stündlich)",
            "absence_calendar": self.model.calendar,
            "absent_now": self.model.absent_now(),
            "absences_known": len(self.model.absences),
            "calendar_error": self.model.calendar_error,
            "days": [d.as_dict() for d in self.model.days],
        }


class NightNeedSensor(_BalanceSensor):
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT  # Mittelwert, kein Zähler (keine device_class energy)
    _attr_suggested_display_precision = 1

    def __init__(self, model, entry_id, platform_name, device_info) -> None:
        super().__init__(model, entry_id, platform_name, device_info, "night", "Nachtbedarf", "mdi:weather-night")

    @property
    def native_value(self) -> Optional[float]:
        return self.model.info.get("night_kwh")


class SurplusSensor(_BalanceSensor):
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT  # Mittelwert, kein Zähler (keine device_class energy)
    _attr_suggested_display_precision = 1

    def __init__(self, model, entry_id, platform_name, device_info) -> None:
        super().__init__(model, entry_id, platform_name, device_info, "surplus", "Solarüberschuss",
                         "mdi:solar-power-variant-outline")

    @property
    def native_value(self) -> Optional[float]:
        return self.model.info.get("surplus_kwh")
