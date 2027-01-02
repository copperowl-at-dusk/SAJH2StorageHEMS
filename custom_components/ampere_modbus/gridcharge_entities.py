"""Grid charging entities: mode, control switch, settings and plan sensor.

The settings live in the integration's storage (not in the inverter); only the
switch "Grid charging control" allows changes on the inverter.  Entity names
come from the translation files via ``translation_key``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .control_entity import async_check_user, ha_error
from .i18n import language_of, tagged

# Mode options; Home Assistant shows them translated.
MODES = ("off", "limit", "auto")

# Number entities: key, unit, min, max, step, icon.
NUMBERS = (
    ("price_limit", "ct/kWh", -20.0, 100.0, 0.1, "mdi:currency-eur"),
    ("target_soc", "%", 10.0, 100.0, 5.0, "mdi:battery-arrow-up"),
    ("charge_kw", "kW", 0.5, 20.0, 0.1, "mdi:flash"),
    ("min_spread", "ct/kWh", 0.0, 30.0, 0.5, "mdi:arrow-expand-vertical"),
    ("efficiency", "%", 60.0, 100.0, 1.0, "mdi:percent"),
    ("pv_credit", "%", 0.0, 100.0, 5.0, "mdi:solar-power"),
    ("price_offset", "ct/kWh", -20.0, 40.0, 0.1, "mdi:plus-minus-variant"),
    ("pred_margin", "%", 0.0, 50.0, 5.0, "mdi:chart-bell-curve-cumulative"),
    ("reserve_hours", "h", 1.0, 48.0, 1.0, "mdi:timer-sand"),
    ("reserve_max_price", "ct/kWh", 0.0, 100.0, 0.5, "mdi:cash-lock"),
    ("feedin_price", "ct/kWh", 0.0, 50.0, 0.1, "mdi:transmission-tower-export"),
)


def controller_for(hass, entry):
    """The grid charging controller of a config entry (or None)."""
    return hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("gridcharge")


class _Base(Entity):
    """Common parts of all grid charging entities."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, ctl, entry_id: str, platform_name: str, device_info: dict[str, Any],
                 key: str, icon: str) -> None:
        """Set unique id, translation key, device and icon."""
        self.ctl = ctl
        self._attr_translation_key = f"gridcharge_{key}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_gridcharge_{key}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        """Write the state whenever the controller changes."""
        self.async_on_remove(self.ctl.async_add_listener(self.async_write_ha_state))

    async def _set(self, key: str, value: Any) -> None:
        """Forward a change to the controller; report problems to the user."""
        await async_check_user(self)
        try:
            await self.ctl.async_set(key, value)
        except PermissionError as err:
            raise ha_error(err) from err
        except ValueError as err:
            raise ha_error(tagged(ValueError, language_of(self.hass), "invalid_value", error=err)) from err


class GridChargeModeSelect(_Base, SelectEntity):
    """Mode: off, price limit or automatic."""

    _attr_options = list(MODES)

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        super().__init__(ctl, entry_id, platform_name, device_info, "mode", "mdi:transmission-tower-import")

    @property
    def current_option(self) -> str:
        """Current mode key."""
        mode = self.ctl.settings["mode"]
        return mode if mode in MODES else "off"

    async def async_select_option(self, option: str) -> None:
        """Set the mode (option keys; Home Assistant shows them translated)."""
        await self._set("mode", option)


class GridChargeActiveSwitch(_Base, SwitchEntity):
    """Off = plan and show only, on = set the charge window on the inverter."""

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        super().__init__(ctl, entry_id, platform_name, device_info, "active", "mdi:shield-check")

    @property
    def is_on(self) -> bool:
        """True while the setting is on."""
        return bool(self.ctl.settings["active"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Tell the card whether writing is allowed at all."""
        return {"write_allowed": self.ctl.write_allowed}

    async def async_turn_on(self, **kwargs) -> None:
        """Switch on (the controller checks whether writing is allowed)."""
        await self._set("active", True)

    async def async_turn_off(self, **kwargs) -> None:
        """Switch off."""
        await self._set("active", False)


class GridChargePredictiveSwitch(_Base, SwitchEntity):
    """Predictive charging: decide from the forecast state of charge instead of the gap to the target."""

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller, unique id, device and icon."""
        super().__init__(ctl, entry_id, platform_name, device_info, "predictive", "mdi:crystal-ball")

    @property
    def is_on(self) -> bool:
        """True while predictive charging is on."""
        return bool(self.ctl.settings.get("predictive"))

    async def async_turn_on(self, **kwargs) -> None:
        """Switch predictive charging on."""
        await self._set("predictive", True)

    async def async_turn_off(self, **kwargs) -> None:
        """Back to target charging."""
        await self._set("predictive", False)


class GridChargeFlagSwitch(_Base, SwitchEntity):
    """On/off setting of grid charging: reserve charging or holding the charge."""

    def __init__(self, ctl, entry_id, platform_name, device_info, key: str, icon: str) -> None:
        """Set up the entity for one boolean setting."""
        super().__init__(ctl, entry_id, platform_name, device_info, key, icon)
        self._key = key

    @property
    def is_on(self) -> bool:
        """True while the setting is on."""
        return bool(self.ctl.settings.get(self._key))

    async def async_turn_on(self, **kwargs) -> None:
        """Switch the setting on."""
        await self._set(self._key, True)

    async def async_turn_off(self, **kwargs) -> None:
        """Switch the setting off."""
        await self._set(self._key, False)


# Boolean settings shown as switches: key, icon.
FLAGS = (("reserve_charge", "mdi:battery-lock"), ("hold", "mdi:battery-clock"), ("target_auto", "mdi:target"),
         ("adapt_caution", "mdi:tune-vertical"), ("shape_power", "mdi:chart-bell-curve"))


class GridChargeNumber(_Base, NumberEntity):
    """One numeric grid charging setting."""

    _attr_mode = NumberMode.SLIDER

    def __init__(self, ctl, entry_id, platform_name, device_info, spec) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        key, unit, lo, hi, step, icon = spec
        super().__init__(ctl, entry_id, platform_name, device_info, key, icon)
        self._key = key
        self._attr_native_unit_of_measurement = unit
        self._attr_native_min_value = lo
        self._attr_native_max_value = hi
        self._attr_native_step = step
        # Rarely changed values go to the configuration section as input boxes.
        if key in ("efficiency", "price_offset"):
            self._attr_entity_category = EntityCategory.CONFIG
            self._attr_mode = NumberMode.BOX

    @property
    def native_max_value(self) -> float:
        """Charging power is limited by the inverter's rated power."""
        if self._key == "charge_kw":
            return round(self.ctl.rated_w() / 1000.0, 1)
        return self._attr_native_max_value

    @property
    def native_value(self) -> float:
        """Current value shown by Home Assistant."""
        return float(self.ctl.settings[self._key])

    async def async_set_native_value(self, value: float) -> None:
        """Pass the new value to the controller (clamped there)."""
        await self._set(self._key, value)


class GridChargePlanSensor(_Base, SensorEntity):
    """State: off | no_prices | no_data | full | waiting | planned | charging."""

    # The price list changes every minute; keep it out of the database.
    _unrecorded_attributes = frozenset({"prices", "est_thresholds", "show_thresholds", "entities", "message", "plan_message", "messages", "plan_messages", "errors",
                                        "soc_forecast", "soc_forecast_base"})

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        """Set up the entity: controller or model, unique id, device and icon."""
        super().__init__(ctl, entry_id, platform_name, device_info, "plan", "mdi:calendar-clock")
        self._entry_id = entry_id

    @property
    def native_value(self) -> str:
        """Current value shown by Home Assistant."""
        return self.ctl.result.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Controller attributes plus the entity ids the card needs."""
        attrs = self.ctl.attributes()
        if self.hass is not None:
            ent = er.async_get(self.hass)
            ids = {}
            # Own settings entities.
            for key, domain in (("mode", "select"), ("active", "switch"), ("predictive", "switch"),
                                *((f[0], "switch") for f in FLAGS),
                                *((n[0], "number") for n in NUMBERS)):
                eid = ent.async_get_entity_id(domain, DOMAIN, f"{DOMAIN}_{self._entry_id}_gridcharge_{key}")
                if eid:
                    ids[key] = eid
            # Entities of reserve and forecast shown in the same card.
            for key, domain, uid in (("backup", "sensor", "backup_reserve"),
                                     ("dunkelflaute", "sensor", "forecast_dunkelflaute"),
                                     ("pv_forecast", "sensor", "forecast_pv"),
                                     ("df_threshold", "number", "dunkelflaute_threshold"),
                                     ("reserve_auto", "switch", "backup_reserve_auto"),
                                     ("reserve_soc", "number", "backup_reserve_manual_soc"),
                                     ("backup_mode", "switch", "backup_mode_active"),
                                     ("backup_mode_soc", "number", "backup_mode_soc"),
                                     ("price_internet", "switch", "price_forecast_internet"),
                                     ("price_plan", "switch", "price_forecast_plan")):
                eid = ent.async_get_entity_id(domain, DOMAIN, f"{DOMAIN}_{self._entry_id}_{uid}")
                if eid:
                    ids[key] = eid
            attrs["entities"] = ids
        return attrs
