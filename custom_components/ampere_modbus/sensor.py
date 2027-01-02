"""Main sensors of the integration plus the sensors of all features (setup of the sensor platform)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    CONF_NAME,
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import ATTR_MANUFACTURER, CONF_BATTERY_NOMINAL_CAPACITY_KWH, DOMAIN
from .hub import SajModbusHub
from homeassistant.helpers import entity_registry as er

from .registers import REGISTERS_BY_KEY, module_index, reported_module_count
from .sensor_ext import RegisterSensor, extended_sensor_registers
from .battery_health import BatteryHealthSensor

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    """Set up SAJ H2 sensors for one config entry."""
    hub_data = hass.data.get(DOMAIN, {}).get(entry.entry_id)

    if not hub_data or "hub" not in hub_data:
        _LOGGER.error(
            "Cannot set up sensors for %s entry %s: hub data missing.",
            DOMAIN,
            entry.entry_id,
        )
        return False

    hub: SajModbusHub = hub_data["hub"]
    hub_name = hub_data.get("name") or entry.data.get(CONF_NAME) or entry.title or DOMAIN

    device_info = {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": hub_name,
        "manufacturer": ATTR_MANUFACTURER,
    }

    entities: list[SensorEntity] = [
        MainSensor(
            entry_id=entry.entry_id,
            platform_name=hub_name,
            hub=hub,
            device_info=device_info,
            description=sensor_description,
        )
        for sensor_description in SENSOR_TYPES.values()
    ]

    if getattr(hub, "extended_read", True):
        module_count = reported_module_count(hub.data)
        entities.extend(
            RegisterSensor(hub, entry.entry_id, hub_name, device_info, reg)
            for reg in extended_sensor_registers(module_count)
        )
        _remove_unreported_module_entities(hass, entry.entry_id, module_count)
        entities.append(
            BatteryHealthSensor(
                hub, entry.entry_id, hub_name, device_info,
                entry.data.get(CONF_BATTERY_NOMINAL_CAPACITY_KWH),
            )
        )

    from .gridcharge_entities import GridChargePlanSensor, controller_for

    ctl = controller_for(hass, entry)
    if ctl is not None:
        entities.append(GridChargePlanSensor(ctl, entry.entry_id, hub_name, device_info))

    from .forecast_ha import DunkelflauteSensor, PvForecastSensor

    fc = hub_data.get("forecast")
    if fc is not None:
        entities += [PvForecastSensor(fc, entry.entry_id, hub_name, device_info),
                     DunkelflauteSensor(fc, entry.entry_id, hub_name, device_info)]

    from .balance_ha import BalanceModelSensor, NightNeedSensor, SurplusSensor

    bal = hub_data.get("balance")
    if bal is not None:
        entities += [BalanceModelSensor(bal, entry.entry_id, hub_name, device_info),
                     NightNeedSensor(bal, entry.entry_id, hub_name, device_info),
                     SurplusSensor(bal, entry.entry_id, hub_name, device_info)]

    sc = hub_data.get("shift")
    if sc is not None:
        from .shift_ha import ShiftSensor

        entities.append(ShiftSensor(sc, entry.entry_id, hub_name, device_info))

    from .clock import InverterClockOffsetSensor

    entities.append(InverterClockOffsetSensor(hub, entry.entry_id, hub_name, device_info))

    from .reserve_ha import BackupEnergySensor, BackupReserveSensor

    reserve = hub_data.get("reserve")
    if reserve is not None:
        entities.append(BackupReserveSensor(reserve, entry.entry_id, hub_name, device_info))
        entities.append(BackupEnergySensor(reserve, entry.entry_id, hub_name, device_info))

    # Overview: signed energy flows (recorded for the chart) and the activity log.
    from .activity import ActivitySensor, FlowSensor

    entities += [FlowSensor(hub, entry.entry_id, device_info, key) for key in ("pv", "battery", "grid", "house")]
    # Own solar forecast (only when switched on in the options).
    solar = hub_data.get("solar")
    if solar is not None:
        from .solar_ha import SolarForecastSensor, SolarPeakPowerSensor

        entities += [SolarForecastSensor(solar, entry.entry_id, device_info),
                     SolarPeakPowerSensor(solar, entry.entry_id, device_info)]
    activity = hub_data.get("activity")
    if activity is not None:
        entities.append(ActivitySensor(activity, entry.entry_id, device_info))
    signals = hub_data.get("signals")
    if signals is not None:
        from .signals_ha import SignalArchiveSensor

        entities.append(SignalArchiveSensor(signals, entry.entry_id, device_info))
    # Shadow balance of the battery (information only).
    prices = hub_data.get("prices")
    if prices is not None:
        from .price_ha import PriceForecastSensor

        entities.append(PriceForecastSensor(prices, entry.entry_id, device_info))
    shadow = hub_data.get("shadow")
    if shadow is not None:
        from .mispel_ha import entities as shadow_entities

        entities += shadow_entities(shadow, entry.entry_id, device_info)

    async_add_entities(entities)
    return True


def _remove_unreported_module_entities(hass, entry_id: str, module_count: int) -> None:
    """Remove registry entries of battery modules the inverter does not report."""
    registry = er.async_get(hass)
    for key in REGISTERS_BY_KEY:
        idx = module_index(key)
        if idx is None or idx <= module_count:
            continue
        unique_id = f"{DOMAIN}_{entry_id}_reg_{key}"
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
        if entity_id:
            _LOGGER.debug("Removing %s: battery module %s not reported by inverter", entity_id, idx)
            registry.async_remove(entity_id)


class MainSensor(CoordinatorEntity, SensorEntity):
    """A main sensor: one value of the hub data, described by a row of ``MAIN_SENSORS``."""

    _attr_has_entity_name = True
    entity_description: SensorEntityDescription

    def __init__(self, entry_id: str, platform_name: str, hub: SajModbusHub,
                 device_info: dict[str, Any], description: SensorEntityDescription) -> None:
        super().__init__(coordinator=hub)
        self._attr_device_info = device_info
        self.entity_description = description
        # The ID keeps the scheme of all earlier versions (entity IDs, history, dashboards).
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{description.key}"
        # Numeric when Home Assistant expects a number (unit or state class set).
        self._numeric = bool(description.native_unit_of_measurement or description.state_class)

    @property
    def available(self) -> bool:
        """Available while the last poll worked and data exists."""
        return bool(self.coordinator.last_update_success and self.coordinator.data)

    @property
    def native_value(self):
        """The value from the hub data; missing or invalid values count as unknown."""
        value = (self.coordinator.data or {}).get(self.entity_description.key)
        if value is None or (isinstance(value, str) and value.strip().lower() in ("", "unknown", "unavailable")):
            return None
        if not self._numeric:
            return value
        try:
            return float(value)
        except (TypeError, ValueError):
            _LOGGER.debug("Non-numeric value for %s ignored: %r", self.entity_description.key, value)
            return None


# ----------------------------------------------------------------------
# Main sensors: key (= key in the hub data, see core_values.py), kind and flags.
# The kind gives unit, device class and state class; flags: "off" = disabled by default,
# "diag" = diagnostic entity; an mdi: name sets the icon.  Names come from the translations.
# ----------------------------------------------------------------------
_KINDS: dict[str, tuple[Optional[str], Optional[SensorDeviceClass], Optional[SensorStateClass]]] = {
    "energy": (UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    "power": (UnitOfPower.WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),
    "voltage": (UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE, SensorStateClass.MEASUREMENT),
    "current": (UnitOfElectricCurrent.AMPERE, SensorDeviceClass.CURRENT, SensorStateClass.MEASUREMENT),
    "temperature": (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    "frequency": (UnitOfFrequency.HERTZ, SensorDeviceClass.FREQUENCY, SensorStateClass.MEASUREMENT),
    "battery": (PERCENTAGE, SensorDeviceClass.BATTERY, SensorStateClass.MEASUREMENT),
    "percent": (PERCENTAGE, None, SensorStateClass.MEASUREMENT),
    "capacity": ("Ah", None, SensorStateClass.MEASUREMENT),
    "number": (None, None, SensorStateClass.MEASUREMENT),
    "text": (None, None, None),
}
_INFO, _PV, _COUNT = "mdi:information-outline", "mdi:solar-power", "mdi:counter"

MAIN_SENSORS: tuple[tuple[str, str, str], ...] = (
    # Device information (diagnostic)
    ("serialnumber", "text", f"diag {_INFO}"),
    *((key, "text", f"off diag {_INFO}") for key in (
        "devicetype", "subtype", "commver", "productcode", "dv", "mcv", "scv",
        "disphwversion", "ctrlhwversion", "powerhwversion")),
    # Status and faults
    ("devicestatus", "text", f"diag {_INFO}"),
    ("devicestatus_raw", "text", f"diag {_COUNT}"),
    ("deviceerror", "text", f"diag {_INFO}"),
    # Battery
    ("batterypercent", "battery", ""),
    ("batterypower", "power", _PV),
    ("batterytemperature", "temperature", ""),
    ("batteryvoltage", "voltage", "off"),
    ("batterycurrent", "current", "off"),
    # PV strings
    *((f"pv{n}power", "power", _PV) for n in (1, 2)),
    *((f"pv{n}{field}", kind, "off") for n in (1, 2) for field, kind in (("volt", "voltage"), ("curr", "current"))),
    ("totalpvpower", "power", _PV),
    # Energy flow directions and grid power
    *((key, "text", _INFO) for key in ("pvflow", "pvflowtext", "batteryflow", "batteryflowtext",
                                         "gridflow", "gridflowtext")),
    ("gridpower", "power", ""),
    # Grid voltage and frequency
    *((f"grid_voltage_l{n}", "voltage", "") for n in (1, 2, 3)),
    ("grid_frequency", "frequency", ""),
    # Energy counters: today and total shown, month and year disabled by default
    *((f"{period}{counter}", "energy", ("" if period in ("daily", "total") else "off")
       + (f" {_PV}" if counter == "pvgeneration" else ""))
      for counter in ("pvgeneration", "chargebattery", "dischargebattery", "gridimportenergy", "gridexportenergy")
      for period in ("daily", "month", "year", "total")),
    # BMS summary and first battery module (diagnostic)
    ("battery_module_count", "number", "diag mdi:battery-outline"),
    ("battery_capacity_ah", "capacity", "diag mdi:battery-high"),
    ("battery_available_capacity", "capacity", "diag mdi:battery-check"),
    ("battery_online_mask", "number", f"diag {_COUNT}"),
    ("battery_1_soc", "battery", "diag"),
    ("battery_1_soh", "percent", "diag mdi:battery-heart-variant"),
    ("battery_1_voltage", "voltage", "diag"),
    ("battery_1_current", "current", "diag"),
    ("battery_1_temperature", "temperature", "diag"),
    ("battery_1_cycles", "number", f"diag {_COUNT}"),
)


def _description(key: str, kind: str, flags: str) -> SensorEntityDescription:
    """Entity description of one main sensor from its table row."""
    unit, device_class, state_class = _KINDS[kind]
    words = flags.split()
    icon = next((w for w in words if w.startswith("mdi:")), None)
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=unit,
        device_class=device_class,
        state_class=state_class,
        icon=icon,
        entity_registry_enabled_default="off" not in words,
        entity_category=EntityCategory.DIAGNOSTIC if "diag" in words else None,
    )


SENSOR_TYPES: dict[str, SensorEntityDescription] = {row[0]: _description(*row) for row in MAIN_SENSORS}
