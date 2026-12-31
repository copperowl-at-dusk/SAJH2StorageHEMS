"""Common base of the register control entities (number, select, time, button).

Operation-tier registers get translated names (see tools/build_translations.py);
expert and locked registers keep the technical English SAJ name so they can be
matched with the protocol document.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Optional

from homeassistant.const import CONF_NAME, EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTR_MANUFACTURER, CONF_WRITE_ADMIN_ONLY, DEFAULT_WRITE_ADMIN_ONLY, DOMAIN
from .hub import SajModbusHub, WriteNotAllowedError, WriteVerifyError
from .i18n import language_of, t, tagged
from .modbus_tcp import ModbusError
from .expert_lock import GRID_RULES
from .registers import Reg, RegisterValueError

_LOGGER = logging.getLogger(__name__)

# Operation registers with their own translated name (translation key "reg_<key>").
TRANSLATED_REGS = frozenset({
    "charge_slot_enable", "discharge_slot_enable", "buzzer", "passive_grid_charge_power",
    "passive_bat_charge_power",
    "ongrid_discharge_depth", "offgrid_discharge_depth", "charge_upper_limit", "app_mode",
    "bat_charge_power_limit", "bat_discharge_power_limit", "grid_max_charge_power", "backup_reserve_soc",
    "tou_outside_mode", "led_mode", "forced_charge_power",
})
# Slot registers share one text per field with the slot number as placeholder.
_SLOT_RE = re.compile(r"^(charge|discharge)(\d)_(start|end|days|power)$")


async def async_check_user(entity) -> Optional[str]:
    """Allow a change only for administrators if the option says so; returns the user id.

    Changes without a user (automations, scripts started by the system, the
    integration itself) are always allowed.  A user change is refused when
    *Writes only by administrators* is on (default) and the user is no admin.

    Raises:
        HomeAssistantError: the user is not an administrator (translated message).
    """
    ctx = getattr(entity, "_context", None)
    user_id = getattr(ctx, "user_id", None) if ctx is not None else None
    if not user_id:
        return None
    platform = getattr(entity, "platform", None)
    entry = getattr(platform, "config_entry", None) if platform is not None else None
    admin_only = (entry.data.get(CONF_WRITE_ADMIN_ONLY, DEFAULT_WRITE_ADMIN_ONLY) if entry is not None
                  else DEFAULT_WRITE_ADMIN_ONLY)
    if admin_only:
        user = await entity.hass.auth.async_get_user(user_id)
        if user is None or not user.is_admin:
            raise ha_error(tagged(HomeAssistantError, language_of(entity.hass), "admin_only"))
    return user_id


def translation_for(reg: Reg) -> Optional[tuple[str, dict[str, str]]]:
    """Translation key and placeholders for a register, or None to keep its English name."""
    # Only registers people operate get translated names.
    if reg.tier != "op":
        return None
    match = _SLOT_RE.match(reg.key)
    if match:
        kind, slot, field = match.groups()
        return f"reg_{kind}_slot_{field}", {"slot": slot}
    if reg.key in TRANSLATED_REGS:
        return f"reg_{reg.key}", {}
    return None


def ha_error(err: Exception) -> HomeAssistantError:
    """Home Assistant error for ``err``; tagged errors keep their translation key.

    With a translation key the frontend shows the message in the viewer's
    language (section "exceptions" of the translation files).
    """
    key = getattr(err, "i18n_key", None)
    if key:
        return HomeAssistantError(str(err), translation_domain=DOMAIN, translation_key=key,
                                  translation_placeholders=getattr(err, "i18n_params", {}))
    return HomeAssistantError(str(err))


def hub_and_device(hass, entry) -> tuple[SajModbusHub | None, str, dict[str, Any]]:
    """Hub, device name and device info of a config entry (hub None if not set up)."""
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


class ControlEntity(CoordinatorEntity):
    """Entity bound to one register of the control area."""

    _platform_key = "control"
    _attr_has_entity_name = True

    def __init__(self, hub: SajModbusHub, entry_id: str, platform_name: str,
                 device_info: dict[str, Any], reg: Reg) -> None:
        """Bind to one register; name from translations or the register table."""
        super().__init__(coordinator=hub)
        self.hub = hub
        self.reg = reg
        self._attr_device_info = device_info
        # Translated name for operation registers, technical name otherwise.
        tr = translation_for(reg)
        if tr:
            self._attr_translation_key, self._attr_translation_placeholders = tr
        else:
            self._attr_name = reg.name
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_{self._platform_key}_{reg.key}"
        # Settings section; only operation registers are enabled by default.
        self._attr_entity_category = EntityCategory.CONFIG
        # Expert registers only with expert mode (switched on/off later by _sync_expert_entities).
        self._attr_entity_registry_enabled_default = (reg.enabled and reg.tier == "op") or (
            reg.tier == "expert" and bool(getattr(hub, "expert_enabled", False)))
        self._attr_icon = "mdi:tune-variant" if reg.tier == "op" else "mdi:wrench-cog"

    @property
    def available(self) -> bool:
        """Available while the hub delivers data."""
        return bool(self.coordinator.last_update_success and self.coordinator.data)

    @property
    def raw_value(self) -> Any:
        """Decoded register value from the last poll."""
        return (self.coordinator.data or {}).get(self.reg.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Register address, tier and whether writing is possible right now."""
        return {
            "register": f"0x{self.reg.address:04X}",
            "tier": self.reg.tier,
            "writable_now": self.hub.can_write(self.reg),
            "plausible": self.hub.plausible(self.reg),
            "description": self.reg.desc,
        }

    async def _write(self, value: Any) -> None:
        """Write through the hub (checks, write, read-back) and report errors to the user.

        Registers with a rule of the grid operator (§ 14a EnWG, § 9 EEG) need a confirmation
        when a person changes them: the first try is refused with a warning, the same value
        again within two minutes is written. Every change is logged and notified.
        """
        user_id = await async_check_user(self)
        rule = GRID_RULES.get(self.reg.key)
        if rule and user_id and self.hub.can_write(self.reg):
            shown = f"{value} {self.reg.unit or ''}".strip()
            if not self.hub.grid_confirm.confirmed(self.reg.key, value, user_id, time.monotonic()):
                raise ha_error(tagged(HomeAssistantError, language_of(self.hass), f"grid_confirm_{rule}",
                                      name=self.reg.name, value=shown))
        try:
            await self.hub.async_write_value(self.reg.key, value, user_id=user_id)
        except (WriteNotAllowedError, RegisterValueError, WriteVerifyError) as err:
            raise ha_error(err) from err
        except ModbusError as err:
            raise ha_error(tagged(HomeAssistantError, language_of(self.hass), "modbus_write_error",
                                  name=self.reg.name, error=err)) from err
        if rule:
            self._grid_notice(rule, value, user_id)

    def _grid_notice(self, rule: str, value: Any, user_id: Optional[str]) -> None:
        """Activity log entry and a notification after a grid-operator setting was written."""
        law = "§ 14a EnWG" if rule == "14a" else "§ 9 EEG"
        shown = f"{value} {self.reg.unit or ''}".strip()
        try:
            from .activity import SRC_SYSTEM, activity_for
            from .i18n import msg

            entry = getattr(getattr(self, "platform", None), "config_entry", None)
            log = activity_for(self.hass, entry.entry_id) if entry is not None else None
            if log is not None:
                log.add(SRC_SYSTEM, "grid_setting", msg("grid_setting_changed", name=self.reg.name, value=shown, rule=law),
                        register=f"0x{self.reg.address:04X}", value=value, rule=rule, by_user=bool(user_id))
            from homeassistant.components import persistent_notification

            persistent_notification.async_create(
                self.hass, t(language_of(self.hass), "grid_setting_changed", name=self.reg.name, value=shown, rule=law),
                title="SAJ H2 Storage HEMS", notification_id=f"{DOMAIN}_grid_{self.reg.key}")
        except Exception:  # noqa: BLE001 - the notice must never undo a successful write
            _LOGGER.debug("Grid setting notice failed", exc_info=True)
