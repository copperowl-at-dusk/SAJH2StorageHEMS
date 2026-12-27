"""Schalter der Integration (Netzladen Steuerung)."""

from __future__ import annotations

from .control_entity import hub_and_device
from .gridcharge_entities import GridChargeActiveSwitch, controller_for


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    hub, name, device_info = hub_and_device(hass, entry)
    ctl = controller_for(hass, entry)
    if hub is None or ctl is None:
        return False
    async_add_entities([GridChargeActiveSwitch(ctl, entry.entry_id, name, device_info)])
    return True
