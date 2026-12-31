"""Buttons: inverter commands (clear faults, set the time, restart) and the re-learn buttons."""

from __future__ import annotations

import asyncio

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .clock import ReadClockButton
from .const import DOMAIN
from .control_entity import async_check_user, ControlEntity, hub_and_device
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
        SajButton(hub, entry.entry_id, name, device_info, CONTROL_BY_KEY[key], value, label)
        for key, value, label in BUTTONS
    )
    async_add_entities([ReadClockButton(hub, entry.entry_id, name, device_info)])
    # Re-learn buttons of the learning modules (only if they are set up).
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    extra = []
    if data.get("balance") is not None:
        extra.append(RelearnButton(data["balance"].async_relearn, entry.entry_id, device_info,
                                   "balance_relearn", "mdi:school-outline"))
    if data.get("shift") is not None:
        extra.append(RelearnButton(data["shift"].async_reset, entry.entry_id, device_info,
                                   "shift_reset", "mdi:restore"))
    async_add_entities(extra)
    return True


class RelearnButton(ButtonEntity):
    """Manual reset of a learning module: forget the learned state and evaluate again."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, action, entry_id: str, device_info, key: str, icon: str) -> None:
        """Bind the button to the module's reset coroutine; the name comes from the translations."""
        self._action = action
        self._attr_translation_key = key
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{key}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    @property
    def extra_state_attributes(self) -> dict:
        """Base attributes; "Clear fault history" is marked for the expert dashboard."""
        attrs = dict(super().extra_state_attributes)
        if self.reg.key == "cmd_clear_faults" and self._value == 1:
            attrs["expert_only"] = True
            attrs["writable_now"] = bool(self.hub.expert_unlocked and self.hub.write_enabled)
        return attrs

    async def async_press(self) -> None:
        """Run the reset (manual)."""
        await async_check_user(self)
        await self._action("manual")


class SajButton(ControlEntity, ButtonEntity):
    """Writes one fixed value to a command register."""

    _platform_key = "button"

    def __init__(self, hub, entry_id, platform_name, device_info, reg, value, label) -> None:
        """Command button for one register and value; the name comes from the translations."""
        super().__init__(hub, entry_id, platform_name, device_info, reg)
        self._value = value
        # Name from the translation files; one register may have several buttons.
        self._attr_translation_key = label
        self._attr_translation_placeholders = {}
        self.__dict__.pop("_attr_name", None)
        suffix = "" if value is None else f"_{value}"
        self._attr_unique_id = f"{self._attr_unique_id}{suffix}"
        # "Clear fault history" needs expert mode, so its button starts disabled.
        expert = bool(getattr(hub, "expert_enabled", False))
        self._attr_entity_registry_enabled_default = (reg.tier == "op" and not (reg.key == "cmd_clear_faults" and value == 1)) \
            or (expert and (reg.tier == "expert" or reg.key == "cmd_clear_faults"))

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
