"""Shadow balance of the battery in Home Assistant (R07, information only).

Samples battery and grid power at every inverter poll, keeps grid and PV energy in
the battery apart (see ``mispel.py``) and offers sensors:

* "Battery grid share" (%) with the daily, monthly and yearly figures as attributes;
* four energy counters for the long-term statistics: charged from the grid,
  charged from PV, house supplied from grid-charged energy, battery into the grid
  (expected to stay at 0: the integration never lets the battery feed the grid).
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfEnergy
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BATTERY_NOMINAL_CAPACITY_KWH,
    CONF_PV_NOMINAL_POWER_KW,
    DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
    DEFAULT_PV_NOMINAL_POWER_KW,
    DOMAIN,
)
from .flows import signed_flows
from .mispel import ShadowBalance

_LOGGER = logging.getLogger(__name__)
STORE_VERSION = 1
SAVE_DELAY = 300


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) else None


class ShadowBalanceModel:
    """Controller: hub listener, store, listeners for the sensors."""

    def __init__(self, hass, entry, hub) -> None:
        self.hass, self.entry, self.hub = hass, entry, hub
        self.balance = ShadowBalance()
        self._store = Store(hass, STORE_VERSION, f"{DOMAIN}.shadow.{entry.entry_id}")
        self._listeners: list[Callable[[], None]] = []
        self._unsub: Optional[Callable[[], None]] = None

    async def async_setup(self) -> None:
        try:
            self.balance = ShadowBalance.from_store(await self._store.async_load())
        except Exception:  # noqa: BLE001 - a broken store means: start again
            _LOGGER.warning("Shadow balance store unreadable, starting empty", exc_info=True)
        self._unsub = self.hub.async_add_listener(self._on_hub)

    async def async_unload(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None
        try:
            await self._store.async_save(self.balance.to_store())
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Shadow balance not saved on unload", exc_info=True)

    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _soc(self) -> Optional[float]:
        d = self.hub.data or {}
        for k in ("battery_1_soc", "bms_bat1_soc", "batterylevel"):
            v = _num(d.get(k))
            if v is not None:
                return v
        return None

    def capacity_kwh(self) -> Optional[float]:
        d = self.hub.data or {}
        v, ah = _num(d.get("battery_1_voltage")), _num(d.get("battery_capacity_ah"))
        if v and ah:
            return round(v * ah / 1000.0, 1)
        return _num(self.entry.data.get(CONF_BATTERY_NOMINAL_CAPACITY_KWH, DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH))

    def kwp(self) -> Optional[float]:
        data = {**self.entry.data, **self.entry.options}
        return _num(data.get(CONF_PV_NOMINAL_POWER_KW, DEFAULT_PV_NOMINAL_POWER_KW))

    def _on_hub(self) -> None:
        try:
            f = signed_flows(self.hub.data or {})
            if self.balance.sample(dt_util.now(), f.get("battery"), f.get("grid"), self._soc(), self.capacity_kwh()):
                self._store.async_delay_save(self.balance.to_store, SAVE_DELAY)
                for cb in list(self._listeners):
                    cb()
        except Exception:  # noqa: BLE001 - the shadow balance must never break the integration
            _LOGGER.debug("Shadow balance sample failed", exc_info=True)

    def summary(self) -> dict[str, Any]:
        return self.balance.summary(dt_util.now().date(), self.kwp())


class _Base(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, model: ShadowBalanceModel, entry_id: str, device_info, key: str) -> None:
        self.model = model
        self._attr_translation_key = f"shadow_{key}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_shadow_{key}"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.model.async_add_listener(self.async_write_ha_state))


class ShadowShareSensor(_Base):
    """Grid share of the battery content; attributes for the card."""

    _attr_native_unit_of_measurement = "%"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:battery-sync"

    def __init__(self, model, entry_id, device_info) -> None:
        super().__init__(model, entry_id, device_info, "grid_share")

    @property
    def native_value(self) -> Optional[float]:
        share = self.model.balance.grid_share
        return round(share * 100, 1) if share is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"ampere_shadow": True, **self.model.summary()}


class ShadowEnergySensor(_Base):
    """Counter of one shadow-balance quantity (kWh, for the long-term statistics)."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_suggested_display_precision = 2

    ICONS = {"grid_to_bat": "mdi:transmission-tower-import", "pv_to_bat": "mdi:solar-power",
             "bat_to_house_grid": "mdi:home-import-outline", "pv_to_grid": "mdi:solar-power-variant",
             "bat_to_grid": "mdi:transmission-tower-export"}

    def __init__(self, model, entry_id, device_info, field: str) -> None:
        super().__init__(model, entry_id, device_info, field)
        self.field = field
        self._attr_icon = self.ICONS.get(field)

    @property
    def native_value(self) -> float:
        return round(self.model.balance.totals.get(self.field, 0.0), 3)


def entities(model: ShadowBalanceModel, entry_id: str, device_info) -> list[SensorEntity]:
    """All sensors of the shadow balance."""
    return [ShadowShareSensor(model, entry_id, device_info),
            *(ShadowEnergySensor(model, entry_id, device_info, f) for f in ShadowEnergySensor.ICONS)]
