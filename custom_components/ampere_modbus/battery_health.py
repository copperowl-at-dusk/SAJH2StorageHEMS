"""Combined sensor "Battery health" for the battery card.

State: ok | warning | fault – only from the BMS fault/warning words
(0xA002/0xA003, 0x400B).  The attributes bundle all values the card shows.
"""

from __future__ import annotations

from typing import Any, Optional

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .registers import BMS_TYPES

# Possible states.
STATE_OK = "ok"
STATE_WARNING = "warning"
STATE_FAULT = "fault"

# Keys of the proven sensors whose history the card shows
TREND_KEYS = {
    "soh": "battery_1_soh",
    "soc": "battery_1_soc",
    "temperature": "battery_1_temperature",
    "voltage": "battery_1_voltage",
}


def _num(value: Any) -> Optional[float]:
    """Float or None for anything that is not a number."""
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def battery_status(data: dict[str, Any]) -> str:
    """Charging/discharging/idle from the energy direction 0x4096, else from the power."""
    flow = data.get("batteryflow", data.get("dir_battery"))
    if flow == 1:
        return "discharging"
    if flow == -1:
        return "charging"
    power = _num(data.get("batterypower"))
    if power is not None and abs(power) > 20:
        return "discharging" if power > 0 else "charging"
    return "idle"


def health_state(data: dict[str, Any]) -> Optional[str]:
    """ok/warning/fault from the BMS words; None before they were read."""
    fault = data.get("bms_bat1_fault")
    warning = data.get("bms_bat1_warning")
    bms_word = data.get("fault_bms")
    if fault is None and warning is None and bms_word is None:
        return None
    if (fault or 0) != 0 or (bms_word or 0) != 0:
        return STATE_FAULT
    if (warning or 0) != 0:
        return STATE_WARNING
    return STATE_OK


def health_attributes(data: dict[str, Any], nominal_kwh: Optional[float]) -> dict[str, Any]:
    """All values of the battery card; full cycles = discharged energy ÷ capacity."""
    voltage = _num(data.get("battery_1_voltage"))
    capacity_ah = _num(data.get("battery_capacity_ah"))
    discharge_total = _num(data.get("bms_bat1_discharge_total"))
    # Preferably from BMS data (voltage × capacity), else the value from the options
    if voltage and capacity_ah:
        nominal_kwh = round(voltage * capacity_ah / 1000.0, 1)
    cycles = None
    if discharge_total is not None and nominal_kwh:
        cycles = round(discharge_total / nominal_kwh)
    module_count = data.get("battery_module_count")
    return {
        "ampere_battery_health": True,
        "status": battery_status(data),
        "module_count": module_count,
        "bms_type": BMS_TYPES.get(data.get("bms1_type"), data.get("bms1_type")),
        "bms_software": data.get("bms1_sw"),
        "bms_hardware": data.get("bms1_hw"),
        "bms_serial": data.get("bms1_serial"),
        "pack_serial": data.get("bat1_serial"),
        "soc": _num(data.get("battery_1_soc")),
        "soh": _num(data.get("battery_1_soh")),
        "voltage": voltage,
        "current": _num(data.get("battery_1_current")),
        "temperature": _num(data.get("battery_1_temperature")),
        "power": _num(data.get("batterypower")),
        "capacity_ah": capacity_ah,
        "nominal_kwh": nominal_kwh,
        "discharge_total_kwh": discharge_total,
        "equivalent_full_cycles": cycles,
        "bms_cycles": data.get("battery_1_cycles"),
        "charge_current_limit": _num(data.get("bms_charge_curr_limit")),
        "discharge_current_limit": _num(data.get("bms_discharge_curr_limit")),
        "fault_word": data.get("bms_bat1_fault"),
        "warning_word": data.get("bms_bat1_warning"),
        "bms_fault_word": data.get("fault_bms"),
        "error_count": data.get("error_count"),
        "today_charge_kwh": _num(data.get("dailychargebattery")),
        "today_discharge_kwh": _num(data.get("dailydischargebattery")),
    }


class AmpereBatteryHealthSensor(CoordinatorEntity, SensorEntity):
    """One sensor with all values for the battery card."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [STATE_OK, STATE_WARNING, STATE_FAULT]
    _attr_icon = "mdi:battery-heart-variant"
    _attr_has_entity_name = True
    _attr_translation_key = "battery_health"

    def __init__(self, hub, entry_id: str, platform_name: str, device_info: dict[str, Any],
                 nominal_kwh: Optional[float]) -> None:
        """Bind to the hub; the configured capacity is only a fallback."""
        super().__init__(coordinator=hub)
        self._entry_id = entry_id
        self._nominal_kwh = nominal_kwh if nominal_kwh and nominal_kwh > 0 else None
        self._attr_device_info = device_info
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_battery_health"

    @property
    def available(self) -> bool:
        """Available while the hub delivers data."""
        return bool(self.coordinator.last_update_success and self.coordinator.data)

    @property
    def native_value(self) -> Optional[str]:
        """Current value shown by Home Assistant."""
        return health_state(self.coordinator.data or {})

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Card values plus the entity ids of the trend sensors."""
        attrs = health_attributes(self.coordinator.data or {}, self._nominal_kwh)
        if self.hass is not None:
            registry = er.async_get(self.hass)
            for name, key in TREND_KEYS.items():
                attrs[f"entity_{name}"] = registry.async_get_entity_id(
                    "sensor", DOMAIN, f"{DOMAIN}_{self._entry_id}_{key}"
                )
        return attrs
