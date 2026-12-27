"""Prognose-Eingang in Home Assistant: Aktion ``set_forecast`` und zwei Sensoren."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Callable, Optional

import voluptuous as vol
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfEnergy
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .forecast import ForecastError, Series, parse_forecast

_LOGGER = logging.getLogger(__name__)

SERVICE_SET_FORECAST = "set_forecast"
SERVICE_SCHEMA = vol.Schema(
    {
        vol.Optional("config_entry_id"): cv.string,
        vol.Required("start"): cv.string,
        vol.Optional("step_minutes", default=15): vol.Coerce(int),
        vol.Optional("pv_kw"): list,
        vol.Optional("dunkelflaute"): list,
        vol.Optional("source"): cv.string,
    }
)


class ForecastInput:
    """Hält die zuletzt gelieferten Reihen einer Anlage."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self.hass = hass
        self.series: dict[str, Series] = {}
        self._store = Store(hass, 1, f"{DOMAIN}.forecast.{entry_id}")
        self._listeners: list[Callable[[], None]] = []
        self._unsub = None

    async def async_setup(self) -> None:
        stored = await self._store.async_load() or {}
        for key, d in stored.items():
            s = Series.from_store(d, parse=dt_util.parse_datetime)
            if s:
                self.series[key] = s
        self._unsub = async_track_time_interval(self.hass, self._async_roll, timedelta(minutes=5))

    @callback
    def _async_roll(self, *_: Any) -> None:
        self._notify()

    def async_unload(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    async def async_update(self, new: dict[str, Series]) -> None:
        self.series.update(new)
        await self._store.async_save({k: s.to_store() for k, s in self.series.items()})
        self._notify()

    def get(self, key: str) -> Optional[Series]:
        s = self.series.get(key)
        return s if s and s.fresh(dt_util.now()) else None

    def pv_energy_kwh(self, hours: float = 24.0) -> Optional[float]:
        s = self.get("pv_kw")
        if s is None:
            return None
        now = dt_util.now()
        return round(s.integral_h(now, now + timedelta(hours=hours)), 2)

    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()


def async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_SET_FORECAST):
        return

    async def _handle(call: ServiceCall) -> ServiceResponse:
        entries = hass.data.get(DOMAIN, {})
        wanted = call.data.get("config_entry_id")
        targets = [v["forecast"] for k, v in entries.items()
                   if isinstance(v, dict) and v.get("forecast") and (not wanted or k == wanted)]
        if not targets:
            raise ServiceValidationError("Keine passende Ampere-Anlage gefunden.")
        try:
            new = parse_forecast(dict(call.data), dt_util.now(), parse=dt_util.parse_datetime)
        except ForecastError as err:
            raise ServiceValidationError(f"Prognose abgelehnt: {err}") from err
        for t in targets:
            await t.async_update(new)
        return {
            "accepted": {k: len(s.values) for k, s in new.items()},
            "start": next(iter(new.values())).start.isoformat(),
            "end": max(s.end for s in new.values()).isoformat(),
            "systems": len(targets),
        }

    hass.services.async_register(DOMAIN, SERVICE_SET_FORECAST, _handle, schema=SERVICE_SCHEMA,
                                 supports_response=SupportsResponse.OPTIONAL)


class _ForecastSensor(SensorEntity):
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"points"})
    _key = ""

    def __init__(self, fc: ForecastInput, entry_id: str, platform_name: str, device_info: dict[str, Any],
                 suffix: str, name: str, icon: str) -> None:
        self.fc = fc
        self._attr_name = f"{platform_name} {name}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_forecast_{suffix}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.fc.async_add_listener(self.async_write_ha_state))

    def _base_attrs(self, s: Optional[Series]) -> dict[str, Any]:
        raw = self.fc.series.get(self._key)
        now = dt_util.now()
        return {
            "ampere_forecast": self._key,
            "fresh": s is not None,
            "start": raw.start.isoformat() if raw else None,
            "end": raw.end.isoformat() if raw else None,
            "step_minutes": int(raw.step.total_seconds() // 60) if raw else None,
            "received": raw.received.isoformat() if raw else None,
            "source": raw.source if raw else None,
            "points": s.points(now) if s else [],
        }


class PvForecastSensor(_ForecastSensor):
    """Zustand: erwartete PV-Energie der nächsten 24 Stunden."""

    _key = "pv_kw"
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_suggested_display_precision = 1

    def __init__(self, fc, entry_id, platform_name, device_info) -> None:
        super().__init__(fc, entry_id, platform_name, device_info, "pv", "PV-Prognose 24 h", "mdi:solar-power-variant")

    @property
    def native_value(self) -> Optional[float]:
        return self.fc.pv_energy_kwh(24.0)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.fc.get(self._key)
        attrs = self._base_attrs(s)
        if s:
            now = dt_util.now()
            midnight = dt_util.start_of_local_day(now) + timedelta(days=1)
            attrs.update({
                "power_now_kw": s.at(now),
                "energy_today_remaining_kwh": round(s.integral_h(now, midnight), 2),
                "energy_tomorrow_kwh": round(s.integral_h(midnight, midnight + timedelta(days=1)), 2),
                "energy_48h_kwh": round(s.integral_h(now, now + timedelta(hours=48)), 2),
            })
        return attrs


class DunkelflauteSensor(_ForecastSensor):
    """Zustand: Dunkelflaute-Wahrscheinlichkeit des laufenden Intervalls in % (Echtzeitwert, aufgezeichnet).

    Höchstwerte der nächsten 24/48 h und die Zeitreihe stehen in den Attributen.
    """

    _key = "dunkelflaute"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, fc, entry_id, platform_name, device_info) -> None:
        super().__init__(fc, entry_id, platform_name, device_info, "dunkelflaute",
                         "Dunkelflaute-Wahrscheinlichkeit", "mdi:weather-cloudy-alert")

    @property
    def native_value(self) -> Optional[float]:
        s = self.fc.get(self._key)
        if s is None:
            return None
        v = s.at(dt_util.now())
        return None if v is None else round(v * 100, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.fc.get(self._key)
        attrs = self._base_attrs(s)
        if s:
            now = dt_util.now()
            pct = lambda v: None if v is None else round(v * 100, 1)  # noqa: E731
            attrs.update({
                "now_pct": pct(s.at(now)),
                "max_24h_pct": pct(s.max_between(now, now + timedelta(hours=24))),
                "max_48h_pct": pct(s.max_between(now, now + timedelta(hours=48))),
            })
        return attrs
