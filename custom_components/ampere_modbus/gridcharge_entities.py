"""Entitäten der Netzladung: Modus, Steuerschalter, Einstellwerte und Plan-Sensor.

Die Einstellungen liegen im Speicher der Integration (nicht im Wechselrichter);
erst der Schalter „Netzladen Steuerung“ erlaubt Eingriffe am Wechselrichter.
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

MODE_LABELS = {"off": "Aus", "limit": "Preisgrenze", "auto": "Automatisch"}
LABEL_TO_MODE = {v: k for k, v in MODE_LABELS.items()}

NUMBERS = (
    # key, Name, Einheit, min, max, step, icon
    ("price_limit", "Netzladen Preisgrenze", "ct/kWh", -20.0, 100.0, 0.1, "mdi:currency-eur"),
    ("target_soc", "Netzladen Ziel-Ladezustand", "%", 10.0, 100.0, 5.0, "mdi:battery-arrow-up"),
    ("charge_kw", "Netzladen Ladeleistung", "kW", 0.5, 20.0, 0.1, "mdi:flash"),
    ("min_spread", "Netzladen Mindestabstand", "ct/kWh", 0.0, 30.0, 0.5, "mdi:arrow-expand-vertical"),
    ("efficiency", "Netzladen Wirkungsgrad", "%", 60.0, 100.0, 1.0, "mdi:percent"),
    ("pv_credit", "Netzladen PV-Anrechnung", "%", 0.0, 100.0, 5.0, "mdi:solar-power"),
    ("price_offset", "Netzladen Preiszuschlag", "ct/kWh", -20.0, 40.0, 0.1, "mdi:plus-minus-variant"),
)


def controller_for(hass, entry):
    return hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("gridcharge")


class _Base(Entity):
    _attr_should_poll = False

    def __init__(self, ctl, entry_id: str, platform_name: str, device_info: dict[str, Any],
                 key: str, name: str, icon: str) -> None:
        self.ctl = ctl
        self._attr_name = f"{platform_name} {name}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_gridcharge_{key}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.ctl.async_add_listener(self.async_write_ha_state))

    async def _set(self, key: str, value: Any) -> None:
        try:
            await self.ctl.async_set(key, value)
        except PermissionError as err:
            raise HomeAssistantError(str(err)) from err
        except ValueError as err:
            raise HomeAssistantError(f"Ungültiger Wert: {err}") from err


class GridChargeModeSelect(_Base, SelectEntity):
    _attr_options = list(MODE_LABELS.values())

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        super().__init__(ctl, entry_id, platform_name, device_info, "mode", "Netzladen Modus",
                         "mdi:transmission-tower-import")

    @property
    def current_option(self) -> str:
        return MODE_LABELS.get(self.ctl.settings["mode"], "Aus")

    async def async_select_option(self, option: str) -> None:
        await self._set("mode", LABEL_TO_MODE[option])


class GridChargeActiveSwitch(_Base, SwitchEntity):
    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        super().__init__(ctl, entry_id, platform_name, device_info, "active", "Netzladen Steuerung",
                         "mdi:shield-check")

    @property
    def is_on(self) -> bool:
        return bool(self.ctl.settings["active"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"write_allowed": self.ctl.write_allowed,
                "hint": "Aus = nur planen und anzeigen, Ein = Ladefenster am Wechselrichter setzen"}

    async def async_turn_on(self, **kwargs) -> None:
        await self._set("active", True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set("active", False)


class GridChargeNumber(_Base, NumberEntity):
    _attr_mode = NumberMode.SLIDER

    def __init__(self, ctl, entry_id, platform_name, device_info, spec) -> None:
        key, name, unit, lo, hi, step, icon = spec
        super().__init__(ctl, entry_id, platform_name, device_info, key, name, icon)
        self._key = key
        self._attr_native_unit_of_measurement = unit
        self._attr_native_min_value = lo
        self._attr_native_max_value = hi
        self._attr_native_step = step
        if key in ("efficiency", "price_offset"):
            self._attr_entity_category = EntityCategory.CONFIG
            self._attr_mode = NumberMode.BOX

    @property
    def native_max_value(self) -> float:
        if self._key == "charge_kw":
            return round(self.ctl.rated_w() / 1000.0, 1)
        return self._attr_native_max_value

    @property
    def native_value(self) -> float:
        return float(self.ctl.settings[self._key])

    async def async_set_native_value(self, value: float) -> None:
        await self._set(self._key, value)


class GridChargePlanSensor(_Base, SensorEntity):
    """Zustand: off | no_prices | no_data | full | waiting | planned | charging."""

    # Preisliste nicht in die Datenbank schreiben (ändert sich jede Minute)
    _unrecorded_attributes = frozenset({"prices", "entities", "message", "plan_message"})

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        super().__init__(ctl, entry_id, platform_name, device_info, "plan", "Netzladen Plan",
                         "mdi:calendar-clock")
        self._entry_id = entry_id

    @property
    def native_value(self) -> str:
        return self.ctl.result.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs = self.ctl.attributes()
        if self.hass is not None:
            ent = er.async_get(self.hass)
            ids = {}
            for key, domain in (("mode", "select"), ("active", "switch"), *((n[0], "number") for n in NUMBERS)):
                eid = ent.async_get_entity_id(domain, DOMAIN, f"{DOMAIN}_{self._entry_id}_gridcharge_{key}")
                if eid:
                    ids[key] = eid
            for key, domain, uid in (("backup", "sensor", "backup_reserve"),
                                     ("dunkelflaute", "sensor", "forecast_dunkelflaute"),
                                     ("pv_forecast", "sensor", "forecast_pv"),
                                     ("df_threshold", "number", "dunkelflaute_threshold")):
                eid = ent.async_get_entity_id(domain, DOMAIN, f"{DOMAIN}_{self._entry_id}_{uid}")
                if eid:
                    ids[key] = eid
            attrs["entities"] = ids
        return attrs
