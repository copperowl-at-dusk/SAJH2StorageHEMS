"""Binary sensors: island mode and grid mode (derived from the device status)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import CONF_NAME, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTR_MANUFACTURER, DOMAIN
from .hub import AmpereStorageProModbusHub

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities) -> bool:
    """Set up Ampere Modbus binary sensors from a config entry."""
    hub_data = hass.data.get(DOMAIN, {}).get(entry.entry_id)

    if not hub_data or "hub" not in hub_data:
        _LOGGER.error(
            "Cannot set up binary sensors for %s entry %s: hub data missing.",
            DOMAIN,
            entry.entry_id,
        )
        return False

    hub: AmpereStorageProModbusHub = hub_data["hub"]
    hub_name = hub_data.get("name") or entry.data.get(CONF_NAME) or entry.title or DOMAIN

    device_info = {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": hub_name,
        "manufacturer": ATTR_MANUFACTURER,
    }

    entities = [AmpereBinarySensor(entry.entry_id, hub, device_info, d) for d in BINARY_SENSOR_TYPES.values()]

    _LOGGER.debug("Adding %s Ampere Modbus binary sensors", len(entities))
    async_add_entities(entities)
    # Feedback of the manual backup reserve (problem while the inverter reports another value).
    reserve = hub_data.get("reserve")
    if reserve is not None:
        from .reserve_ha import BackupConfirmedSensor

        async_add_entities([BackupConfirmedSensor(reserve, entry.entry_id, hub_name, device_info)])

    return True


# Operating mode of the inverter from register 4004H (3 = off-grid, 4 = on-grid).
_MODE_CODE = {"island_mode": 3, "grid_mode": 4}

BINARY_SENSOR_TYPES: dict[str, BinarySensorEntityDescription] = {
    key: BinarySensorEntityDescription(key=key, translation_key=key, icon=icon,
                                       entity_category=EntityCategory.DIAGNOSTIC)
    for key, icon in (("island_mode", "mdi:transmission-tower-off"), ("grid_mode", "mdi:transmission-tower"))
}


class AmpereBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Island or grid mode, from the operating mode the hub reads."""

    _attr_has_entity_name = True

    def __init__(self, entry_id: str, hub: AmpereStorageProModbusHub, device_info: dict[str, Any],
                 description: BinarySensorEntityDescription) -> None:
        super().__init__(coordinator=hub)
        self._attr_device_info = device_info
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_binary_{description.key}"

    @property
    def available(self) -> bool:
        """Available while the last poll worked and the operating mode is known."""
        data = self.coordinator.data or {}
        return bool(self.coordinator.last_update_success and data
                    and (self.entity_description.key in data or "devicestatus_raw" in data))

    @property
    def is_on(self) -> Optional[bool]:
        """On in the matching operating mode; unknown without a usable mode."""
        data = self.coordinator.data or {}
        value = data.get(self.entity_description.key)
        if isinstance(value, bool):
            return value
        try:
            return int(data["devicestatus_raw"]) == _MODE_CODE[self.entity_description.key]
        except (KeyError, TypeError, ValueError):
            return None
