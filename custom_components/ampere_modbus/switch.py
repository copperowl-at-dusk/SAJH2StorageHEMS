"""Switches of the integration: grid charging control, solar shift control and automatic backup reserve."""

from __future__ import annotations

from .control_entity import hub_and_device
from .gridcharge_entities import (FLAGS, GridChargeActiveSwitch, GridChargeFlagSwitch,
                                  GridChargePredictiveSwitch, controller_for)


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    """Create the control switches of the features that are set up."""
    hub, name, device_info = hub_and_device(hass, entry)
    ctl = controller_for(hass, entry)
    if hub is None or ctl is None:
        return False
    async_add_entities([GridChargeActiveSwitch(ctl, entry.entry_id, name, device_info),
                        GridChargePredictiveSwitch(ctl, entry.entry_id, name, device_info),
                        *(GridChargeFlagSwitch(ctl, entry.entry_id, name, device_info, k, icon) for k, icon in FLAGS)])
    sc = hass.data.get("ampere_modbus", {}).get(entry.entry_id, {}).get("shift")
    if sc is not None:
        from .shift_ha import ShiftActiveSwitch
        async_add_entities([ShiftActiveSwitch(sc, entry.entry_id, name, device_info)])
    reserve = hass.data.get("ampere_modbus", {}).get(entry.entry_id, {}).get("reserve")
    if reserve is not None:
        from .reserve_ha import BackupModeSwitch, BackupReserveAutoSwitch
        async_add_entities([BackupReserveAutoSwitch(reserve, entry.entry_id, name, device_info),
                            BackupModeSwitch(reserve, entry.entry_id, name, device_info)])
    prices = hass.data.get("ampere_modbus", {}).get(entry.entry_id, {}).get("prices")
    if prices is not None:
        from .price_ha import PriceInternetSwitch, PricePlanSwitch
        async_add_entities([PriceInternetSwitch(prices, entry.entry_id, device_info),
                            PricePlanSwitch(prices, entry.entry_id, device_info)])
    return True
