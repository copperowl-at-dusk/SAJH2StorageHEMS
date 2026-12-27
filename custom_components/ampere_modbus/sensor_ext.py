"""Sensoren für alle zusätzlich gelesenen Register (aus registers.py erzeugt)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .registers import BLOCKS, Reg, module_index, reported_module_count, weekdays_text

_UNIT_CLASS = {
    "V": SensorDeviceClass.VOLTAGE,
    "A": SensorDeviceClass.CURRENT,
    "W": SensorDeviceClass.POWER,
    "VA": SensorDeviceClass.APPARENT_POWER,
    "kWh": SensorDeviceClass.ENERGY,
    "Hz": SensorDeviceClass.FREQUENCY,
    "°C": SensorDeviceClass.TEMPERATURE,
    "h": SensorDeviceClass.DURATION,
    "s": SensorDeviceClass.DURATION,
    "min": SensorDeviceClass.DURATION,
}
_UNIT_HA = {"mA": "mA", "mV": "mV", "kΩ": "kΩ"}


def extended_sensor_registers(module_count: int = 4) -> list[Reg]:
    """Alle gelesenen Register ohne eigene Steuer-Entität.

    Module oberhalb der gemeldeten Anzahl werden weggelassen.
    """
    out: list[Reg] = []
    seen: set[str] = set()
    for block in BLOCKS:
        for reg in block.regs:
            if reg.key in seen:
                continue
            seen.add(reg.key)
            if reg.access == "RW" and reg.tier in ("op", "expert"):
                continue  # number/select/time zeigt den Wert bereits
            idx = module_index(reg.key)
            if idx is not None and idx > module_count:
                continue  # Modul vom Wechselrichter nicht gemeldet
            out.append(reg)
    return out


class AmpereRegisterSensor(CoordinatorEntity, SensorEntity):
    """Sensor für ein Register aus registers.py."""

    def __init__(self, hub, entry_id: str, platform_name: str, device_info: dict[str, Any], reg: Reg) -> None:
        super().__init__(coordinator=hub)
        self.reg = reg
        self._attr_device_info = device_info
        self._attr_name = f"{platform_name} {reg.name}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_reg_{reg.key}"
        self._attr_entity_registry_enabled_default = reg.enabled
        numeric = reg.options is None and reg.dtype not in ("str", "raw", "datetime", "time")
        self._numeric = numeric
        if reg.dtype == "datetime":
            self._attr_icon = "mdi:clock-outline"
        if numeric:
            self._attr_native_unit_of_measurement = _UNIT_HA.get(reg.unit, reg.unit)
            dc = _UNIT_CLASS.get(reg.unit or "")
            if reg.unit == "%" and ("soc" in reg.key and "limit" not in reg.key):
                dc = SensorDeviceClass.BATTERY
            if dc:
                self._attr_device_class = dc
            if reg.unit == "kWh":
                self._attr_state_class = (
                    SensorStateClass.TOTAL_INCREASING if reg.key.endswith("_total") else SensorStateClass.TOTAL
                )
            elif reg.unit and reg.unit not in ("Ah", "min", "h", "s") and not reg.key.startswith(("bms_prot", "bms_charge_volt", "bms_discharge_cutoff")):
                self._attr_state_class = SensorStateClass.MEASUREMENT
        if reg.tier == "locked" or reg.address >= 0x8E00 or reg.key.startswith(("fault_", "drm_", "error_", "setting_", "running_")):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        return bool(self.coordinator.last_update_success and self.coordinator.data)

    @property
    def native_value(self):
        v = (self.coordinator.data or {}).get(self.reg.key)
        if v is None:
            return None
        if self.reg.options is not None and isinstance(v, int):
            return self.reg.options.get(v, f"Unknown ({v})")
        return v

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {"register": f"0x{self.reg.address:04X}"}
        if self.reg.note:
            attrs["note"] = self.reg.note
        if self.reg.key.endswith("_days"):
            attrs["weekdays"] = weekdays_text((self.coordinator.data or {}).get(self.reg.key))
        return attrs
