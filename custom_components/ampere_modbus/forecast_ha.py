"""Forecast input in Home Assistant: action ``set_forecast`` and two sensors."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Callable, Optional

import voluptuous as vol
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfEnergy
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import CONF_WRITE_ADMIN_ONLY, DEFAULT_WRITE_ADMIN_ONLY, DOMAIN
from .forecast import ForecastError, Series, parse_forecast
from .i18n import language_of, t

_LOGGER = logging.getLogger(__name__)

SERVICE_SET_FORECAST = "set_forecast"
# Arguments of the action (checked in detail by parse_forecast).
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
    """Holds the series last delivered for one system."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Prepare storage; data is loaded in async_setup."""
        self.hass = hass
        self.series: dict[str, Series] = {}
        self._store = Store(hass, 1, f"{DOMAIN}.forecast.{entry_id}")
        self._listeners: list[Callable[[], None]] = []
        self._unsub = None

    async def async_setup(self) -> None:
        """Load stored series and refresh the sensors every 5 minutes."""
        stored = await self._store.async_load() or {}
        for key, d in stored.items():
            s = Series.from_store(d, parse=dt_util.parse_datetime)
            if s:
                self.series[key] = s
        self._unsub = async_track_time_interval(self.hass, self._async_roll, timedelta(minutes=5))

    @callback
    def _async_roll(self, *_: Any) -> None:
        """Time moves on: the current interval changes."""
        self._notify()

    def async_unload(self) -> None:
        """Stop the refresh timer."""
        if self._unsub:
            self._unsub()
            self._unsub = None

    async def async_update(self, new: dict[str, Series]) -> None:
        """Replace the given series, store them and update the sensors."""
        self.series.update(new)
        await self._store.async_save({k: s.to_store() for k, s in self.series.items()})
        self._notify()

    def get(self, key: str) -> Optional[Series]:
        """A series if it is still fresh, else None."""
        s = self.series.get(key)
        return s if s and s.fresh(dt_util.now()) else None

    def pv_energy_kwh(self, hours: float = 24.0) -> Optional[float]:
        """Expected PV energy of the next ``hours`` in kWh."""
        s = self.get("pv_kw")
        if s is None:
            return None
        now = dt_util.now()
        return round(s.integral_h(now, now + timedelta(hours=hours)), 2)

    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        """Register an entity callback; returns the function that removes it."""
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        """Tell all sensors to write their state."""
        for cb in list(self._listeners):
            cb()


def async_register_services(hass: HomeAssistant) -> None:
    """Register the action ``ampere_modbus.set_forecast`` once."""
    if hass.services.has_service(DOMAIN, SERVICE_SET_FORECAST):
        return

    async def _handle(call: ServiceCall) -> ServiceResponse:
        """Check the data and hand it to all (or the chosen) systems."""
        lang = language_of(hass)
        # Target systems: all, or the given config entry.
        entries = hass.data.get(DOMAIN, {})
        wanted = call.data.get("config_entry_id")
        targets = [v["forecast"] for k, v in entries.items()
                   if isinstance(v, dict) and v.get("forecast") and (not wanted or k == wanted)]
        if not targets:
            raise ServiceValidationError(t(lang, "fc_no_system"), translation_domain=DOMAIN, translation_key="fc_no_system")
        # The forecast steers grid charging: a user call needs admin rights while
        # "Writes only by administrators" is on for a target system (automations have no user).
        if call.context.user_id:
            keys = [k for k, v in entries.items() if isinstance(v, dict) and v.get("forecast") and (not wanted or k == wanted)]
            strict = any((hass.config_entries.async_get_entry(k).data if hass.config_entries.async_get_entry(k) else {})
                         .get(CONF_WRITE_ADMIN_ONLY, DEFAULT_WRITE_ADMIN_ONLY) for k in keys)
            user = await hass.auth.async_get_user(call.context.user_id)
            if strict and (user is None or not user.is_admin):
                raise HomeAssistantError(t(lang, "admin_only"), translation_domain=DOMAIN, translation_key="admin_only")
        try:
            new = parse_forecast(dict(call.data), dt_util.now(), parse=dt_util.parse_datetime)
        except ForecastError as err:
            raise ServiceValidationError(
                t(lang, "fc_rejected", error=err.text(lang)), translation_domain=DOMAIN,
                translation_key=err.text_key, translation_placeholders={k: str(v) for k, v in err.params.items()},
            ) from err
        for target in targets:
            await target.async_update(new)
        # Answer for the caller (visible in developer tools and scripts).
        return {
            "accepted": {k: len(s.values) for k, s in new.items()},
            "start": next(iter(new.values())).start.isoformat(),
            "end": max(s.end for s in new.values()).isoformat(),
            "systems": len(targets),
        }

    hass.services.async_register(DOMAIN, SERVICE_SET_FORECAST, _handle, schema=SERVICE_SCHEMA,
                                 supports_response=SupportsResponse.OPTIONAL)


class _ForecastSensor(SensorEntity):
    """Common parts of both forecast sensors."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({"points"})
    _key = ""

    def __init__(self, fc: ForecastInput, entry_id: str, platform_name: str, device_info: dict[str, Any],
                 suffix: str, icon: str) -> None:
        """Set unique id, translation key, device and icon."""
        self.fc = fc
        self._attr_translation_key = f"forecast_{suffix}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_forecast_{suffix}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        """Write the state whenever new data arrives."""
        self.async_on_remove(self.fc.async_add_listener(self.async_write_ha_state))

    def _base_attrs(self, s: Optional[Series]) -> dict[str, Any]:
        """Attributes shared by both sensors (raw data, even if outdated)."""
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
    """State: expected PV energy of the next 24 hours."""

    _key = "pv_kw"
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_suggested_display_precision = 1

    def __init__(self, fc, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        super().__init__(fc, entry_id, platform_name, device_info, "pv", "mdi:solar-power-variant")

    @property
    def native_value(self) -> Optional[float]:
        """Current value shown by Home Assistant."""
        return self.fc.pv_energy_kwh(24.0)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Power now and energies for today, tomorrow and 48 h."""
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
    """State: dark-doldrums probability of the running interval in % (real-time value, recorded).

    Maxima of the next 24/48 h and the series are in the attributes.
    """

    _key = "dunkelflaute"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, fc, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        super().__init__(fc, entry_id, platform_name, device_info, "dunkelflaute", "mdi:weather-cloudy-alert")

    @property
    def native_value(self) -> Optional[float]:
        """Probability of the current interval in %."""
        s = self.fc.get(self._key)
        if s is None:
            return None
        v = s.at(dt_util.now())
        return None if v is None else round(v * 100, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Current value and maxima of the next 24 and 48 hours in %."""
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
