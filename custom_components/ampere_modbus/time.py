"""Time entities: start/end of the 7 charge and 7 discharge slots."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity

from .control_entity import AmpereControlEntity, hub_and_device
from .registers import CONTROL


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    """Create one time entity per writable time register."""
    hub, name, device_info = hub_and_device(hass, entry)
    if hub is None:
        return False
    async_add_entities(
        AmpereTime(hub, entry.entry_id, name, device_info, reg)
        for reg in CONTROL
        if reg.dtype == "time" and reg.access == "RW"
    )
    return True


class AmpereTime(AmpereControlEntity, TimeEntity):
    """A slot start or end time (register holds hour << 8 | minute)."""

    _platform_key = "time"

    @property
    def native_value(self) -> time | None:
        """Decoded "HH:MM" as a time, None before the first read."""
        v = self.raw_value
        if not isinstance(v, str) or ":" not in v:
            return None
        h, m = v.split(":")
        return time(int(h), int(m))

    async def async_set_value(self, value: time) -> None:
        """Write the new time through the hub (checked and read back)."""
        await self._write(value)
