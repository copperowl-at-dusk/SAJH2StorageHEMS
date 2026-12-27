"""Sensor "Backup reserve" (kWh, real-time value is recorded) with a preview for dark doldrums."""

from __future__ import annotations

from typing import Any, Optional

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfEnergy
from homeassistant.core import callback
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_BATTERY_NOMINAL_CAPACITY_KWH, DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH, DOMAIN
from .reserve import DailyLoadLearner, backup_kwh, forecast_points, need_kwh, reserve_soc_for

DEFAULT_THRESHOLD = 50.0   # % dark-doldrums probability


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

    async def async_setup(self) -> None:
        """Load learned daily loads and the threshold."""
        stored = await self._store.async_load() or {}
        self.learner = DailyLoadLearner(stored.get("learner"))
        self.threshold = float(stored.get("threshold", DEFAULT_THRESHOLD))

    def _save(self) -> None:
        """Save delayed by 30 s (the learner changes with every poll)."""
        self._store.async_delay_save(lambda: {"learner": self.learner.to_store(), "threshold": self.threshold}, 30)

    async def async_set_threshold(self, value: float) -> None:
        """Set the dark-doldrums threshold (0–100 %) and update the entities."""
        self.threshold = max(0.0, min(100.0, float(value)))
        self._save()
        for cb in list(self._listeners):
            cb()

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
        soc_needed = reserve_soc_for(need, cap, offgrid, upper) if need and cap else None
        # Preview from the dark-doldrums series of the outer control loop.
        df = self.forecast.get("dunkelflaute") if self.forecast else None
        pts = df.points(dt_util.now()) if df else []
        return {
            "kwh": now_kwh, "capacity": cap, "ongrid": ongrid, "offgrid": offgrid,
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
    _unrecorded_attributes = frozenset({"forecast_points", "daily_loads"})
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
        """Every poll feeds the daily load learner."""
        self.model.feed()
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
            "capacity_kwh": s["capacity"],
            "need_12h_kwh": s["need"],
            "need_source": "night" if self.model.balance and self.model.balance.info.get("need_12h_kwh") else "daily",
            "reserve_soc_needed": s["soc_needed"],
            "dunkelflaute_threshold": self.model.threshold,
            "learned_days": len(self.model.learner.days),
            "daily_loads": self.model.learner.days,
            "forecast_points": s["points"],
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
        await self.model.async_set_threshold(value)
