"""Gemeinsame Basis für Steuer-Entitäten (number, select, time, button)."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.const import CONF_NAME, EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTR_MANUFACTURER, DOMAIN
from .hub import AmpereStorageProModbusHub, WriteNotAllowedError, WriteVerifyError
from .modbus_tcp import ModbusError
from .registers import Reg, RegisterValueError

_LOGGER = logging.getLogger(__name__)


def hub_and_device(hass, entry) -> tuple[AmpereStorageProModbusHub | None, str, dict[str, Any]]:
    hub_data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if not hub_data or "hub" not in hub_data:
        return None, "", {}
    name = hub_data.get("name") or entry.data.get(CONF_NAME) or entry.title or DOMAIN
    device_info = {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": name,
        "manufacturer": ATTR_MANUFACTURER,
    }
    return hub_data["hub"], name, device_info


class AmpereControlEntity(CoordinatorEntity):
    """Entity bound to one register of the control area."""

    _platform_key = "control"

    def __init__(self, hub: AmpereStorageProModbusHub, entry_id: str, platform_name: str,
                 device_info: dict[str, Any], reg: Reg) -> None:
        super().__init__(coordinator=hub)
        self.hub = hub
        self.reg = reg
        self._attr_device_info = device_info
        self._attr_name = f"{platform_name} {reg.name}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{self._platform_key}_{reg.key}"
        self._attr_entity_category = EntityCategory.CONFIG
        self._attr_entity_registry_enabled_default = reg.enabled and reg.tier == "op"
        self._attr_icon = "mdi:tune-variant" if reg.tier == "op" else "mdi:wrench-cog"

    @property
    def available(self) -> bool:
        return bool(self.coordinator.last_update_success and self.coordinator.data)

    @property
    def raw_value(self) -> Any:
        return (self.coordinator.data or {}).get(self.reg.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "register": f"0x{self.reg.address:04X}",
            "tier": self.reg.tier,
            "writable_now": self.hub.can_write(self.reg),
            "description": self.reg.desc,
        }

    async def _write(self, value: Any) -> None:
        try:
            await self.hub.async_write_value(self.reg.key, value)
        except (WriteNotAllowedError, RegisterValueError, WriteVerifyError) as err:
            raise HomeAssistantError(str(err)) from err
        except ModbusError as err:
            raise HomeAssistantError(f"Modbus-Fehler beim Schreiben von {self.reg.name}: {err}") from err
