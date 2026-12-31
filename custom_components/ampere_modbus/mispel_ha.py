"""Shadow balance of the battery in Home Assistant (R07, information only).

Samples battery and grid power at every inverter poll, keeps grid and PV energy in
the battery apart (see ``mispel.py``) and offers sensors:

* "Battery grid share" (%) with the daily, monthly and yearly figures as attributes;
* energy counters for the long-term statistics: charged from the grid, charged
  from PV, house supplied from the grid part and from the PV part, PV into the grid,
  battery into the grid (expected to stay at 0: the integration never lets the
  battery feed the grid).

Figures move at every poll (the running quarter hour is counted live).  On the first
start the balance is rebuilt once from the history Home Assistant has recorded for
the signed battery and grid power (default 10 days), so it does not start at zero.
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
    CONF_SHADOW_DEADBAND_KW,
    CONF_SHADOW_TOL_KWH,
    CONF_SHADOW_TOL_PCT,
    DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
    DEFAULT_PV_NOMINAL_POWER_KW,
    DEFAULT_SHADOW_DEADBAND_KW,
    DEFAULT_SHADOW_TOL_KWH,
    DEFAULT_SHADOW_TOL_PCT,
    DOMAIN,
)
from .flows import signed_flows
from .mispel import ShadowBalance, rebuild, replay_points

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
        self.view: ShadowBalance = self.balance       # balance with the running quarter counted
        self._ready = True                            # False while the history is replayed

    async def async_setup(self) -> None:
        try:
            self.balance = ShadowBalance.from_store(await self._store.async_load())
        except Exception:  # noqa: BLE001 - a broken store means: start again
            _LOGGER.warning("Shadow balance store unreadable, starting empty", exc_info=True)
        if abs(self.balance.deadband_w - self.deadband_w()) > 0.5:
            # Another deadband: recount once from the history with the new value.
            self.balance.backfilled = False
        self.balance.deadband_w = self.deadband_w()
        self.view = self.balance
        self._unsub = self.hub.async_add_listener(self._on_hub)
        if not self.balance.backfilled:
            self._ready = False
            self.entry.async_create_background_task(self.hass, self._async_backfill(), "shadow balance backfill")

    def _entity_ids(self) -> dict[str, str]:
        """Entity ids of the signed battery and grid power and of the state of charge."""
        from homeassistant.helpers import entity_registry as er

        reg = er.async_get(self.hass)
        eid = self.entry.entry_id
        out: dict[str, str] = {}
        for key, uids in (("battery", (f"{DOMAIN}_{eid}_flow_battery",)),
                          ("grid", (f"{DOMAIN}_{eid}_flow_grid",)),
                          ("soc", (f"{DOMAIN}_{eid}_battery_1_soc", f"{DOMAIN}_{eid}_reg_battery_1_soc",
                                   f"{DOMAIN}_{eid}_batterylevel", f"{DOMAIN}_{eid}_reg_bms_bat1_soc"))):
            for uid in uids:
                entity_id = reg.async_get_entity_id("sensor", DOMAIN, uid)
                if entity_id:
                    out[key] = entity_id
                    break
        return out

    async def _async_backfill(self) -> None:
        """Rebuild the balance once from the recorded history (the live minutes are part of it)."""
        try:
            from datetime import timedelta

            from homeassistant.components.recorder import get_instance, history

            ids = self._entity_ids()
            if "battery" not in ids or "grid" not in ids:
                _LOGGER.info("Shadow balance: no recorded battery/grid power found, counting from now on")
                self.balance.backfilled = True
                return
            rec = get_instance(self.hass)
            end = dt_util.now()
            start = end - timedelta(days=max(1, int(getattr(rec, "keep_days", 10) or 10)))
            states = await rec.async_add_executor_job(
                history.get_significant_states, self.hass, start, end, list(ids.values()), None, True, False, False, True)
            key_of = {v: k for k, v in ids.items()}
            changes = []
            for entity_id, items in states.items():
                for st in items:
                    when = getattr(st, "last_changed", None)
                    if when is None:
                        continue
                    try:
                        value: Optional[float] = float(st.state)
                    except (TypeError, ValueError):
                        value = None
                    changes.append((max(dt_util.as_local(when), start), key_of[entity_id], value))
            changes.sort(key=lambda c: c[0])
            rebuilt = await self.hass.async_add_executor_job(
                lambda: rebuild(replay_points(changes, end), self.capacity_kwh(), self.deadband_w()))
            if rebuilt.first is None:
                _LOGGER.info("Shadow balance: recorded history is empty, counting from now on")
                self.balance.backfilled = True
                return
            self.balance = rebuilt
            _LOGGER.info("Shadow balance rebuilt from the history since %s (%s state changes)",
                         rebuilt.first, len(changes))
        except Exception:  # noqa: BLE001 - without history the balance simply counts from now on
            _LOGGER.warning("Shadow balance: history could not be read, counting from now on", exc_info=True)
            self.balance.backfilled = True
        finally:
            self._ready = True
            self.view = self.balance.live()
            self._store.async_delay_save(self.balance.to_store, 1)
            for cb in list(self._listeners):
                cb()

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

    def _opt(self, key: str, default: float) -> float:
        data = {**self.entry.data, **self.entry.options}
        v = _num(data.get(key))
        return v if v is not None and v >= 0 else default

    def deadband_w(self) -> float:
        return self._opt(CONF_SHADOW_DEADBAND_KW, DEFAULT_SHADOW_DEADBAND_KW) * 1000.0

    def kwp(self) -> Optional[float]:
        data = {**self.entry.data, **self.entry.options}
        return _num(data.get(CONF_PV_NOMINAL_POWER_KW, DEFAULT_PV_NOMINAL_POWER_KW))

    def _on_hub(self) -> None:
        if not self._ready:
            return
        try:
            f = signed_flows(self.hub.data or {})
            if self.balance.sample(dt_util.now(), f.get("battery"), f.get("grid"), self._soc(), self.capacity_kwh()):
                self._store.async_delay_save(self.balance.to_store, SAVE_DELAY)
            self.view = self.balance.live()
            for cb in list(self._listeners):
                cb()
        except Exception:  # noqa: BLE001 - the shadow balance must never break the integration
            _LOGGER.debug("Shadow balance sample failed", exc_info=True)

    def summary(self) -> dict[str, Any]:
        return self.view.summary(dt_util.now().date(), self.kwp(),
                                 self._opt(CONF_SHADOW_TOL_KWH, DEFAULT_SHADOW_TOL_KWH),
                                 self._opt(CONF_SHADOW_TOL_PCT, DEFAULT_SHADOW_TOL_PCT))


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
        share = self.model.view.grid_share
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
             "bat_to_house_grid": "mdi:home-import-outline", "bat_to_house_pv": "mdi:home-lightning-bolt-outline",
             "pv_to_grid": "mdi:solar-power-variant", "bat_to_grid_tol": "mdi:sine-wave",
             "bat_to_grid": "mdi:transmission-tower-export"}

    def __init__(self, model, entry_id, device_info, field: str) -> None:
        super().__init__(model, entry_id, device_info, field)
        self.field = field
        self._attr_icon = self.ICONS.get(field)

    @property
    def native_value(self) -> float:
        return round(self.model.view.totals.get(self.field, 0.0), 3)


def entities(model: ShadowBalanceModel, entry_id: str, device_info) -> list[SensorEntity]:
    """All sensors of the shadow balance."""
    return [ShadowShareSensor(model, entry_id, device_info),
            *(ShadowEnergySensor(model, entry_id, device_info, f) for f in ShadowEnergySensor.ICONS)]
