"""Auswahl-Steuerregister (Betriebsart, Passivbetrieb, Einspeisemodus …)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity

from .control_entity import AmpereControlEntity, hub_and_device
from .gridcharge_entities import GridChargeModeSelect, controller_for
from .registers import CONTROL


def select_registers():
    return [r for r in CONTROL if r.access == "RW" and r.tier in ("op", "expert") and r.options]


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    hub, name, device_info = hub_and_device(hass, entry)
    if hub is None:
        return False
    async_add_entities(
        AmpereSelect(hub, entry.entry_id, name, device_info, reg) for reg in select_registers()
    )
    ctl = controller_for(hass, entry)
    if ctl is not None:
        async_add_entities([GridChargeModeSelect(ctl, entry.entry_id, name, device_info)])
    sc = hass.data.get("ampere_modbus", {}).get(entry.entry_id, {}).get("shift")
    if sc is not None:
        from .shift_ha import ShiftModeSelect
        async_add_entities([ShiftModeSelect(sc, entry.entry_id, name, device_info)])
    return True


class AmpereSelect(AmpereControlEntity, SelectEntity):
    _platform_key = "select"

    def __init__(self, *args) -> None:
        super().__init__(*args)
        self._by_label = {label: code for code, label in self.reg.options.items()}
        self._attr_options = list(self.reg.options.values())

    @property
    def current_option(self):
        v = self.raw_value
        return self.reg.options.get(v) if isinstance(v, int) else None

    async def async_select_option(self, option: str) -> None:
        await self._write(self._by_label[option])
