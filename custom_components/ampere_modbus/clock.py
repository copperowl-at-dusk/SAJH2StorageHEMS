"""Inverter clock: offset as a sensor and a button "Read inverter time"."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from homeassistant.components.button import ButtonEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .control_entity import ha_error
from .i18n import language_of, tagged
from .modbus_tcp import ModbusError

READ_UID = "button_read_time"
SYNC_UID = "button_cmd_set_time"
OFFSET_UID = "inverter_clock_offset"


class InverterClockOffsetSensor(CoordinatorEntity, SensorEntity):
    """State: inverter clock minus Home Assistant clock in seconds (at the time of reading)."""

    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:clock-alert-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_translation_key = "inverter_clock_offset"

    def __init__(self, hub, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the hub, which measures the offset when it reads 0x4000."""
        super().__init__(coordinator=hub)
        self._entry_id = entry_id
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{OFFSET_UID}"
        self._attr_device_info = device_info

    @property
    def native_value(self) -> Optional[int]:
        """Offset in seconds, None until the clock was read once."""
        return (self.coordinator.data or {}).get("inverter_clock_offset")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Inverter time, read time and the button entities for the clock card."""
        d = self.coordinator.data or {}
        ids = {}
        if self.hass is not None:
            reg = er.async_get(self.hass)
            for key, domain, uid in (("sync", "button", SYNC_UID), ("read", "button", READ_UID)):
                eid = reg.async_get_entity_id(domain, DOMAIN, f"{DOMAIN}_{self._entry_id}_{uid}")
                if eid:
                    ids[key] = eid
        return {
            "ampere_clock": True,
            "inverter_time": d.get("inverter_time"),
            "read_at": d.get("inverter_time_read_at"),
            "write_allowed": bool(getattr(self.coordinator, "write_enabled", False)),
            "entities": ids,
        }


class ReadClockButton(ButtonEntity):
    """Reads the inverter clock at once (read only, no write permission needed)."""

    _attr_icon = "mdi:clock-check-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_translation_key = "read_time"

    def __init__(self, hub, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        """Bind to the hub."""
        self.hub = hub
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{READ_UID}"
        self._attr_device_info = device_info

    async def async_press(self) -> None:
        """Read 0x4000 now; the offset sensor updates with the result.

        Raises:
            HomeAssistantError: the clock could not be read (translated message).
        """
        try:
            await self.hub.async_read_clock()
        except (ModbusError, asyncio.TimeoutError) as err:
            raise ha_error(tagged(HomeAssistantError, language_of(self.hass), "clock_read_failed", error=err)) from err
