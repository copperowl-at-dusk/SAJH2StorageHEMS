"""Command buttons: clear faults, set the time, restart (expert)."""

from __future__ import annotations

import asyncio

from homeassistant.components.button import ButtonEntity
from homeassistant.util import dt as dt_util

from .clock import ReadClockButton
from .control_entity import AmpereControlEntity, hub_and_device
from .registers import CONTROL_BY_KEY

# (register key, value written, translation key)
BUTTONS = [
    ("cmd_clear_faults", 2, "clear_current_fault"),
    ("cmd_clear_faults", 1, "clear_fault_history"),
    ("cmd_set_time", None, "sync_time"),
    ("cmd_restart", 1, "restart"),
]


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    """Create the command buttons and the read-time button."""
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
    """Writes one fixed value to a command register."""

    _platform_key = "button"

    def __init__(self, hub, entry_id, platform_name, device_info, reg, value, label) -> None:
        super().__init__(hub, entry_id, platform_name, device_info, reg)
        self._value = value
        # Name from the translation files; one register may have several buttons.
        self._attr_translation_key = label
        self._attr_translation_placeholders = {}
        if hasattr(self, "_attr_name"):
            del self._attr_name
        suffix = "" if value is None else f"_{value}"
        self._attr_unique_id = f"{self._attr_unique_id}{suffix}"
        self._attr_entity_registry_enabled_default = reg.tier == "op"

    async def async_press(self) -> None:
        """Send the command; after setting the time, read it back."""
        value = self._value
        if self.reg.key == "cmd_set_time":
            value = "now"  # the hub takes the local time right before sending
        await self._write(value)
        if self.reg.key == "cmd_set_time":
            # read the result back so the remaining offset is visible
            await asyncio.sleep(1.5)
            try:
                await self.hub.async_read_clock()
            except Exception:  # reading is only a confirmation
                pass
