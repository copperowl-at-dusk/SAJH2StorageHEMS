"""Number entities: control registers (limits, powers, slot weekdays/power) and feature settings."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode

from .const import DOMAIN
from .control_entity import ControlEntity, hub_and_device
from .gridcharge_entities import GridChargeNumber, NUMBERS, controller_for
from .registers import CONTROL


def number_registers():
    """Writable registers without options and not of type time."""
    return [
        r for r in CONTROL
        if r.access == "RW" and r.tier in ("op", "expert") and r.options is None and r.dtype != "time"
    ]


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    """Register numbers, then the numbers of grid charging, reserve and solar shift."""
    hub, name, device_info = hub_and_device(hass, entry)
    if hub is None:
        return False
    async_add_entities(
        SajNumber(hub, entry.entry_id, name, device_info, reg) for reg in number_registers()
    )
    ctl = controller_for(hass, entry)
    if ctl is not None:
        async_add_entities([GridChargeNumber(ctl, entry.entry_id, name, device_info, spec) for spec in NUMBERS])
    reserve = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("reserve")
    if reserve is not None:
        from .reserve_ha import BackupModeSocNumber, BackupReserveManualNumber, DunkelflauteThresholdNumber, MinSocNumber
        async_add_entities([DunkelflauteThresholdNumber(reserve, entry.entry_id, name, device_info),
                            BackupReserveManualNumber(reserve, entry.entry_id, name, device_info),
                            BackupModeSocNumber(reserve, entry.entry_id, name, device_info),
                            MinSocNumber(reserve, "ongrid_discharge_depth", entry.entry_id, device_info),
                            MinSocNumber(reserve, "offgrid_discharge_depth", entry.entry_id, device_info)])
    sc = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("shift")
    if sc is not None:
        from .shift_ha import NUMBERS as SHIFT_NUMBERS, ShiftNumber
        async_add_entities([ShiftNumber(sc, entry.entry_id, name, device_info, spec) for spec in SHIFT_NUMBERS])
    return True


class SajNumber(ControlEntity, NumberEntity):
    """A numeric control register; range and step come from the register table."""

    _platform_key = "number"

    def __init__(self, *args) -> None:
        """Take min, max, step and unit from the register (box input, no slider)."""
        super().__init__(*args)
        reg = self.reg
        self._attr_native_min_value = float(reg.min if reg.min is not None else 0)
        self._attr_native_max_value = float(reg.max if reg.max is not None else 65535 * reg.scale)
        self._attr_native_step = float(reg.step or reg.scale)
        self._attr_native_unit_of_measurement = reg.unit
        self._attr_mode = NumberMode.BOX

    @property
    def native_value(self):
        """Current value as float, None before the first read."""
        v = self.raw_value
        return float(v) if isinstance(v, (int, float)) else None

    async def async_set_native_value(self, value: float) -> None:
        """Write the new value through the hub (checked and read back)."""
        await self._write(value)
