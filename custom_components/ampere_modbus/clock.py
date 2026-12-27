"""Uhrzeit des Wechselrichters: Abweichung als Sensor, Knopf „Uhrzeit abrufen“."""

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
from .modbus_tcp import ModbusError

READ_UID = "button_read_time"
SYNC_UID = "button_cmd_set_time"
OFFSET_UID = "inverter_clock_offset"


class InverterClockOffsetSensor(CoordinatorEntity, SensorEntity):
    """Zustand: Wechselrichter-Uhr minus Home-Assistant-Uhr in Sekunden (zum Lesezeitpunkt)."""

    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:clock-alert-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        super().__init__(coordinator=hub)
        self._entry_id = entry_id
        self._attr_name = f"{platform_name} Inverter Clock Offset"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{OFFSET_UID}"
        self._attr_device_info = device_info

    @property
    def native_value(self) -> Optional[int]:
        return (self.coordinator.data or {}).get("inverter_clock_offset")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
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
    """Liest die Uhrzeit des Wechselrichters sofort (nur lesen, keine Freigabe nötig)."""

    _attr_icon = "mdi:clock-check-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub, entry_id: str, platform_name: str, device_info: dict[str, Any]) -> None:
        self.hub = hub
        self._attr_name = f"{platform_name} Read Inverter Time"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{READ_UID}"
        self._attr_device_info = device_info

    async def async_press(self) -> None:
        try:
            await self.hub.async_read_clock()
        except (ModbusError, asyncio.TimeoutError) as err:
            raise HomeAssistantError(f"Uhrzeit konnte nicht gelesen werden: {err}") from err
