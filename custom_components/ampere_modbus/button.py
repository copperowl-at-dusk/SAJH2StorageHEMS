"""Befehle: Fehler quittieren, Uhrzeit setzen, Neustart (Experte)."""

from __future__ import annotations

import asyncio

from homeassistant.components.button import ButtonEntity
from homeassistant.util import dt as dt_util

from .clock import ReadClockButton
from .control_entity import AmpereControlEntity, hub_and_device
from .registers import CONTROL_BY_KEY

# (Schlüssel, Wert, Name)
BUTTONS = [
    ("cmd_clear_faults", 2, "Clear Current Fault"),
    ("cmd_clear_faults", 1, "Clear Fault History"),
    ("cmd_set_time", None, "Sync Inverter Time"),
    ("cmd_restart", 1, "Restart Inverter"),
]


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    hub, name, device_info = hub_and_device(hass, entry)
    if hub is None:
        return False
    async_add_entities(
        AmpereButton(hub, entry.entry_id, name, device_info, CONTROL_BY_KEY[key], value, label)
        for key, value, label in BUTTONS
    )
    async_add_entities([ReadClockButton(hub, entry.entry_id, name, device_info)])
    return True


class AmpereButton(AmpereControlEntity, ButtonEntity):
    _platform_key = "button"

    def __init__(self, hub, entry_id, platform_name, device_info, reg, value, label) -> None:
        super().__init__(hub, entry_id, platform_name, device_info, reg)
        self._value = value
        self._attr_name = f"{platform_name} {label}"
        suffix = "" if value is None else f"_{value}"
        self._attr_unique_id = f"{self._attr_unique_id}{suffix}"
        self._attr_entity_registry_enabled_default = reg.tier == "op"

    async def async_press(self) -> None:
        value = self._value
        if self.reg.key == "cmd_set_time":
            value = "now"  # lokale Zeit wird im Hub unmittelbar vor dem Senden bestimmt
        await self._write(value)
        if self.reg.key == "cmd_set_time":
            # Ergebnis sofort zurücklesen, damit die Abweichung sichtbar ist
            await asyncio.sleep(1.5)
            try:
                await self.hub.async_read_clock()
            except Exception:  # Lesen ist nur eine Bestätigung
                pass
