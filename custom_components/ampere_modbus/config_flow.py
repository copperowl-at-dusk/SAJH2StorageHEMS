"""Setup and options dialogs.

Both dialogs use the same form.  Options are written back into the entry data
(the integration reads only ``entry.data``), and the entry reloads to apply
them.  Writing to the inverter stays off until the user enables it here.
"""

from __future__ import annotations

import json
import ipaddress
import re
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT, CONF_SCAN_INTERVAL
from homeassistant.core import callback
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers import selector

from .const import (
    CONF_WRITE_ADMIN_ONLY,
    CONF_DASHBOARD,
    CONF_DASHBOARD_ADMIN,
    DEFAULT_DASHBOARD,
    DEFAULT_DASHBOARD_ADMIN,
    DEFAULT_WRITE_ADMIN_ONLY,
    CONF_UNIT,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UNIT,
    DOMAIN,
    CONF_BATTERY_NOMINAL_CAPACITY_KWH,
    CONF_PV_NOMINAL_POWER_KW,
    CONF_INVERTER_NOMINAL_POWER_KW,
    CONF_PV_FEED_IN_LIMIT_PERCENT,
    CONF_BASE_LOAD_W,
    CONF_FLEXIBLE_LOAD_AVAILABLE_W,
    CONF_MAX_STORAGE_CHARGE_POWER_W,
    CONF_CLIPPING_SAFETY_RESERVE_W,
    CONF_EXPERT_PW_HASH,
    CONF_EXPERT_WRITE,
    CONF_SHADOW_DEADBAND_KW,
    CONF_SHADOW_TOL_KWH,
    CONF_SHADOW_TOL_PCT,
    CONF_ABSENCE_CALENDAR,
    CONF_EXTRA_CALENDAR,
    CONF_PV_FORECAST_ENTITY,
    CONF_TIBBER_HOME,
    CONF_EXTENDED_READ,
    CONF_WRITE_ENABLED,
    DEFAULT_EXPERT_WRITE,
    DEFAULT_SHADOW_DEADBAND_KW,
    DEFAULT_SHADOW_TOL_KWH,
    DEFAULT_SHADOW_TOL_PCT,
    DEFAULT_EXTENDED_READ,
    DEFAULT_WRITE_ENABLED,
    DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
    DEFAULT_PV_NOMINAL_POWER_KW,
    DEFAULT_INVERTER_NOMINAL_POWER_KW,
    DEFAULT_PV_FEED_IN_LIMIT_PERCENT,
    DEFAULT_BASE_LOAD_W,
    DEFAULT_FLEXIBLE_LOAD_AVAILABLE_W,
    DEFAULT_MAX_STORAGE_CHARGE_POWER_W,
    DEFAULT_CLIPPING_SAFETY_RESERVE_W,
    CONF_PV_AZIMUTH,
    CONF_PV_TILT,
    CONF_SOLAR_ENABLED,
    CONF_SOLAR_NN,
    CONF_SOLCAST_API_KEY,
    CONF_SOLCAST_SITE,
    CONF_PV_LINK_PENDING,
    CONF_USE_FORECAST_SOLAR,
    CONF_USE_OPEN_METEO,
    DEFAULT_PV_AZIMUTH,
    DEFAULT_PV_TILT,
)


def _default_for_required_string(
    defaults: dict[str, Any], key: str, fallback: str | None = None
) -> str | type[vol.UNDEFINED]:
    """Return a valid default for a required string field."""
    value = defaults.get(key, fallback)
    if value is None:
        return vol.UNDEFINED
    return str(value)


# Power options are entered in kW (one unit for all power fields); stored in W as before.
KW_FIELDS = {
    "base_load_kw": CONF_BASE_LOAD_W,
    "flexible_load_available_kw": CONF_FLEXIBLE_LOAD_AVAILABLE_W,
    "max_storage_charge_power_kw": CONF_MAX_STORAGE_CHARGE_POWER_W,
    "clipping_safety_reserve_kw": CONF_CLIPPING_SAFETY_RESERVE_W,
}
KW_FIELDS_INV = {w: k for k, w in KW_FIELDS.items()}
EXPERT_PW_CHANGE = "expert_password_change"     # options only: ask for a new password


def _kw(watts: Any) -> float:
    """W → kW for the form (3 decimals)."""
    try:
        return round(float(watts) / 1000.0, 3)
    except (TypeError, ValueError):
        return 0.0


def _data_schema(defaults: dict[str, Any] | None = None, options: bool = False) -> vol.Schema:
    """Return the config/options schema with optional defaults."""
    defaults = defaults or {}

    fields = dict(
        {
            vol.Required(
                CONF_NAME,
                default=_default_for_required_string(defaults, CONF_NAME, DEFAULT_NAME),
            ): cv.string,
            vol.Required(
                CONF_HOST,
                default=_default_for_required_string(defaults, CONF_HOST, None),
            ): cv.string,
            vol.Required(
                CONF_PORT,
                default=defaults.get(CONF_PORT, DEFAULT_PORT),
            ): cv.port,
            vol.Optional(
                CONF_UNIT,
                default=defaults.get(CONF_UNIT, DEFAULT_UNIT),
            ): vol.All(vol.Coerce(int), vol.Range(min=0, max=247)),
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): vol.All(vol.Coerce(int), vol.Range(min=5, max=300)),

            # Technical system parameters
            vol.Optional(
                CONF_BATTERY_NOMINAL_CAPACITY_KWH,
                default=defaults.get(
                    CONF_BATTERY_NOMINAL_CAPACITY_KWH,
                    DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
                ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(
                CONF_PV_NOMINAL_POWER_KW,
                default=defaults.get(
                    CONF_PV_NOMINAL_POWER_KW,
                    DEFAULT_PV_NOMINAL_POWER_KW,
                ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(
                CONF_INVERTER_NOMINAL_POWER_KW,
                default=defaults.get(
                    CONF_INVERTER_NOMINAL_POWER_KW,
                    DEFAULT_INVERTER_NOMINAL_POWER_KW,
                ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(
                CONF_PV_FEED_IN_LIMIT_PERCENT,
                default=defaults.get(
                    CONF_PV_FEED_IN_LIMIT_PERCENT,
                    DEFAULT_PV_FEED_IN_LIMIT_PERCENT,
                ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)),
            vol.Optional(
                KW_FIELDS_INV[CONF_BASE_LOAD_W],
                default=_kw(defaults.get(CONF_BASE_LOAD_W, DEFAULT_BASE_LOAD_W)),
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(
                KW_FIELDS_INV[CONF_FLEXIBLE_LOAD_AVAILABLE_W],
                default=_kw(defaults.get(CONF_FLEXIBLE_LOAD_AVAILABLE_W, DEFAULT_FLEXIBLE_LOAD_AVAILABLE_W)),
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(
                KW_FIELDS_INV[CONF_MAX_STORAGE_CHARGE_POWER_W],
                default=_kw(defaults.get(CONF_MAX_STORAGE_CHARGE_POWER_W, DEFAULT_MAX_STORAGE_CHARGE_POWER_W)),
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(
                KW_FIELDS_INV[CONF_CLIPPING_SAFETY_RESERVE_W],
                default=_kw(defaults.get(CONF_CLIPPING_SAFETY_RESERVE_W, DEFAULT_CLIPPING_SAFETY_RESERVE_W)),
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),

            # Register access
            # Shadow balance: tolerance for the regulation overshoot of the zero-export control
            vol.Optional(
                CONF_SHADOW_DEADBAND_KW,
                default=defaults.get(CONF_SHADOW_DEADBAND_KW, DEFAULT_SHADOW_DEADBAND_KW),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=2)),
            vol.Optional(
                CONF_SHADOW_TOL_KWH,
                default=defaults.get(CONF_SHADOW_TOL_KWH, DEFAULT_SHADOW_TOL_KWH),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=10)),
            vol.Optional(
                CONF_SHADOW_TOL_PCT,
                default=defaults.get(CONF_SHADOW_TOL_PCT, DEFAULT_SHADOW_TOL_PCT),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)),
            vol.Optional(
                CONF_EXTENDED_READ,
                default=defaults.get(CONF_EXTENDED_READ, DEFAULT_EXTENDED_READ),
            ): cv.boolean,
            vol.Optional(
                CONF_WRITE_ENABLED,
                default=defaults.get(CONF_WRITE_ENABLED, DEFAULT_WRITE_ENABLED),
            ): cv.boolean,
            vol.Optional(
                CONF_EXPERT_WRITE,
                default=defaults.get(CONF_EXPERT_WRITE, DEFAULT_EXPERT_WRITE),
            ): cv.boolean,
            vol.Optional(
                CONF_WRITE_ADMIN_ONLY,
                default=defaults.get(CONF_WRITE_ADMIN_ONLY, DEFAULT_WRITE_ADMIN_ONLY),
            ): cv.boolean,
            # Own dashboard "PV-Anlage" in the sidebar (created and kept up to date by the integration)
            vol.Optional(
                CONF_DASHBOARD,
                default=defaults.get(CONF_DASHBOARD, DEFAULT_DASHBOARD),
            ): cv.boolean,
            vol.Optional(
                CONF_DASHBOARD_ADMIN,
                default=defaults.get(CONF_DASHBOARD_ADMIN, DEFAULT_DASHBOARD_ADMIN),
            ): cv.boolean,

            # Grid charging (prices from the Tibber integration, optional PV forecast)
            vol.Optional(
                CONF_TIBBER_HOME,
                description={"suggested_value": defaults.get(CONF_TIBBER_HOME) or ""},
            ): cv.string,
            vol.Optional(
                CONF_PV_FORECAST_ENTITY,
                description={"suggested_value": defaults.get(CONF_PV_FORECAST_ENTITY)},
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            # Absence calendar (e.g. a local calendar "Abwesenheiten")
            vol.Optional(
                CONF_ABSENCE_CALENDAR,
                description={"suggested_value": defaults.get(CONF_ABSENCE_CALENDAR)},
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar")),
            # Calendar of periods with higher demand (parties, preparations)
            vol.Optional(
                CONF_EXTRA_CALENDAR,
                description={"suggested_value": defaults.get(CONF_EXTRA_CALENDAR)},
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar")),
        }
    )
    if options:
        # "Change password" right after the expert switch (asks for the current password first).
        ordered = {}
        for key, value in fields.items():
            ordered[key] = value
            if key == CONF_EXPERT_WRITE:
                ordered[vol.Optional(EXPERT_PW_CHANGE, default=False)] = cv.boolean
        fields = ordered
    return vol.Schema(fields)



DATA_SCHEMA = _data_schema()


# One part of a host name (RFC 1123): letters, digits and hyphens, 1–63 characters,
# no hyphen at the start or the end.
_HOST_LABEL = re.compile(r"(?!-)[A-Za-z0-9-]{1,63}(?<!-)")


def is_valid_host(value: Any) -> bool:
    """IPv4/IPv6 address or host name after RFC 1123 (at most 253 characters, trailing dot allowed)."""
    if not isinstance(value, str) or not value.strip():
        return False
    host = value.strip()
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    name = host[:-1] if host.endswith(".") else host
    parts = name.split(".")
    if all(part.isdigit() for part in parts):
        return False        # only numbers: meant as an IP address, but not a valid one (typo)
    return 0 < len(name) <= 253 and all(_HOST_LABEL.fullmatch(part) for part in parts)


def _normalize_user_input(user_input: dict[str, Any]) -> dict[str, Any]:
    """Normalize user-provided config values."""
    normalized = dict(user_input)
    # Power fields come in kW and are stored in W.
    for kw_key, w_key in KW_FIELDS.items():
        if kw_key in normalized:
            value = normalized.pop(kw_key)
            normalized[w_key] = None if value in (None, "") else float(value) * 1000.0
    normalized.pop(EXPERT_PW_CHANGE, None)

    # Trim text fields; an empty name falls back to the default.
    if CONF_HOST in normalized and isinstance(normalized[CONF_HOST], str):
        normalized[CONF_HOST] = normalized[CONF_HOST].strip()

    if CONF_NAME in normalized and isinstance(normalized[CONF_NAME], str):
        normalized[CONF_NAME] = normalized[CONF_NAME].strip() or DEFAULT_NAME

    float_defaults = {
        CONF_BATTERY_NOMINAL_CAPACITY_KWH: DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
        CONF_PV_NOMINAL_POWER_KW: DEFAULT_PV_NOMINAL_POWER_KW,
        CONF_INVERTER_NOMINAL_POWER_KW: DEFAULT_INVERTER_NOMINAL_POWER_KW,
        CONF_PV_FEED_IN_LIMIT_PERCENT: DEFAULT_PV_FEED_IN_LIMIT_PERCENT,
        CONF_BASE_LOAD_W: DEFAULT_BASE_LOAD_W,
        CONF_FLEXIBLE_LOAD_AVAILABLE_W: DEFAULT_FLEXIBLE_LOAD_AVAILABLE_W,
        CONF_MAX_STORAGE_CHARGE_POWER_W: DEFAULT_MAX_STORAGE_CHARGE_POWER_W,
        CONF_CLIPPING_SAFETY_RESERVE_W: DEFAULT_CLIPPING_SAFETY_RESERVE_W,
        CONF_SHADOW_DEADBAND_KW: DEFAULT_SHADOW_DEADBAND_KW,
        CONF_SHADOW_TOL_KWH: DEFAULT_SHADOW_TOL_KWH,
        CONF_SHADOW_TOL_PCT: DEFAULT_SHADOW_TOL_PCT,
    }

    # Switches are always stored as booleans.
    for key, default in (
        (CONF_EXTENDED_READ, DEFAULT_EXTENDED_READ),
        (CONF_WRITE_ENABLED, DEFAULT_WRITE_ENABLED),
        (CONF_EXPERT_WRITE, DEFAULT_EXPERT_WRITE),
        (CONF_WRITE_ADMIN_ONLY, DEFAULT_WRITE_ADMIN_ONLY),
        (CONF_DASHBOARD, DEFAULT_DASHBOARD),
        (CONF_DASHBOARD_ADMIN, DEFAULT_DASHBOARD_ADMIN),
    ):
        normalized[key] = bool(normalized.get(key, default))

    # Optional texts and entity selectors: empty means "not used" (None).
    for key in (CONF_TIBBER_HOME, CONF_PV_FORECAST_ENTITY, CONF_ABSENCE_CALENDAR, CONF_EXTRA_CALENDAR):
        value = normalized.get(key)
        normalized[key] = value.strip() if isinstance(value, str) and value.strip() else None

    # Plant parameters as floats, defaults for empty fields.
    for key, default in float_defaults.items():
        if key not in normalized or normalized[key] in (None, ""):
            normalized[key] = float(default)
        else:
            normalized[key] = float(normalized[key])

    return normalized


def _expert_pw_schema(change: bool = False) -> vol.Schema:
    """Password fields (shown as password inputs); for a change the current password first."""
    pw = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
    fields = {vol.Required("expert_password_current"): pw} if change else {}
    fields.update({vol.Required("expert_password"): pw, vol.Required("expert_password_repeat"): pw})
    return vol.Schema(fields)


def _expert_pw_result(user_input: dict[str, Any]) -> tuple[str | None, str | None]:
    """(new hash, error key) for a new password."""
    from .expert_lock import hash_password, password_problem

    pw, again = user_input.get("expert_password") or "", user_input.get("expert_password_repeat") or ""
    problem = password_problem(pw, again)
    if problem:
        return None, problem
    return hash_password(pw), None


class SajConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """SAJ H2 Modbus config flow."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Handle the initial setup step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            user_input = _normalize_user_input(user_input)

            if not is_valid_host(user_input[CONF_HOST]):
                errors[CONF_HOST] = "invalid_host"
            else:
                # One entry per inverter: host, port and unit id identify it.
                unique_id = (
                    f"{user_input[CONF_HOST]}:"
                    f"{user_input[CONF_PORT]}:"
                    f"{user_input.get(CONF_UNIT, DEFAULT_UNIT)}"
                )

                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                if user_input.get(CONF_EXPERT_WRITE):
                    # Expert mode needs a password before the entry is created.
                    self._pending = user_input
                    return await self.async_step_expert_password()
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_expert_password(self, user_input: dict[str, Any] | None = None):
        """Set the expert password (required when expert mode is switched on)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            new_hash, error = _expert_pw_result(user_input)
            if error:
                errors["base"] = error
            else:
                data = {**self._pending, CONF_EXPERT_PW_HASH: new_hash}
                return self.async_create_entry(title=data[CONF_NAME], data=data)
        return self.async_show_form(step_id="expert_password", data_schema=_expert_pw_schema(), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Return the options flow handler for this config entry."""
        return SajOptionsFlow(config_entry)


class SajOptionsFlow(config_entries.OptionsFlow):
    """Handle SAJ H2 options changes."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize the options flow.

        Do not assign to self.config_entry.
        In current Home Assistant versions OptionsFlow already exposes
        config_entry as a read-only property.
        """
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        """Options as a guided menu: connection and plant, solar forecast, Solcast."""
        return self.async_show_menu(step_id="init", menu_options=["general", "solar", "solcast"])

    def _current(self) -> dict[str, Any]:
        """Current values (entry data plus any old options)."""
        return {**self._config_entry.data, **self._config_entry.options}

    def _save(self, changes: dict[str, Any], title: str | None = None):
        """Merge changes into the entry data (the single source) and finish; the entry reloads."""
        new_data = {**self._config_entry.data, **self._config_entry.options}
        new_data.update(changes)
        self.hass.config_entries.async_update_entry(
            self._config_entry, title=title or self._config_entry.title, data=new_data, options={},
        )
        return self.async_create_entry(title="", data={})

    async def async_step_general(self, user_input: dict[str, Any] | None = None):
        """Connection, plant data, register access, grid charging and absence calendar."""
        errors: dict[str, str] = {}
        if user_input is not None:
            change = bool(user_input.get(EXPERT_PW_CHANGE))
            user_input = _normalize_user_input(user_input)
            has_hash = bool(self._current().get(CONF_EXPERT_PW_HASH))
            if not is_valid_host(user_input[CONF_HOST]):
                errors[CONF_HOST] = "invalid_host"
            elif user_input.get(CONF_EXPERT_WRITE) and not has_hash:
                # Expert mode on for the first time: a password is needed.
                self._pending = user_input
                return await self.async_step_expert_password()
            elif user_input.get(CONF_EXPERT_WRITE) and change:
                # Change only with the current password.
                self._pending = user_input
                return await self.async_step_expert_password_change()
            else:
                # Everything else saves at once; the password stays stored even when expert mode is
                # switched off, so switching off and on again does not allow setting a new one.
                return self._save(user_input, user_input[CONF_NAME])
        return self.async_show_form(step_id="general", data_schema=_data_schema(self._current(), options=True),
                                    errors=errors)

    async def async_step_expert_password(self, user_input: dict[str, Any] | None = None):
        """Set the first expert password."""
        errors: dict[str, str] = {}
        if user_input is not None:
            new_hash, error = _expert_pw_result(user_input)
            if error:
                errors["base"] = error
            else:
                return self._save({**self._pending, CONF_EXPERT_PW_HASH: new_hash}, self._pending[CONF_NAME])
        return self.async_show_form(step_id="expert_password", data_schema=_expert_pw_schema(), errors=errors)

    async def async_step_expert_password_change(self, user_input: dict[str, Any] | None = None):
        """Change the expert password: current password first (same limit on wrong attempts as unlocking)."""
        import time

        from .expert_lock import ExpertLock

        errors: dict[str, str] = {}
        if user_input is not None:
            stored = self._current().get(CONF_EXPERT_PW_HASH)
            hub = (self.hass.data.get(DOMAIN, {}).get(self._config_entry.entry_id) or {}).get("hub")
            lock = getattr(hub, "expert_lock", None) or ExpertLock(stored)
            res = lock.check(user_input.get("expert_password_current") or "", time.monotonic())
            if res == "blocked":
                errors["base"] = "expert_blocked_flow"
            elif res != "ok":
                errors["base"] = "expert_wrong_current"
            else:
                new_hash, error = _expert_pw_result(user_input)
                if error:
                    errors["base"] = error
                else:
                    return self._save({**self._pending, CONF_EXPERT_PW_HASH: new_hash}, self._pending[CONF_NAME])
        return self.async_show_form(step_id="expert_password_change", data_schema=_expert_pw_schema(change=True),
                                    errors=errors)

    def _own_solar_entity(self) -> str | None:
        """Entity id of this entry's own solar forecast sensor (None before its first start)."""
        from homeassistant.helpers import entity_registry as er

        return er.async_get(self.hass).async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_{self._config_entry.entry_id}_solar_forecast")

    async def async_step_solar(self, user_input: dict[str, Any] | None = None):
        """Own solar forecast: switch, module plane and the sources without account.

        The forecast works as soon as one source is on; further sources (Solcast)
        can be added later, one at a time.
        """
        cur = self._current()
        errors: dict[str, str] = {}
        if user_input is not None:
            enabled = bool(user_input.get(CONF_SOLAR_ENABLED))
            has_solcast = bool(cur.get(CONF_SOLCAST_API_KEY) and cur.get(CONF_SOLCAST_SITE))
            if enabled and not (user_input.get(CONF_USE_OPEN_METEO) or user_input.get(CONF_USE_FORECAST_SOLAR) or has_solcast):
                errors["base"] = "no_source"
            else:
                changes = {}
                own = self._own_solar_entity()
                if not enabled and own and cur.get(CONF_PV_FORECAST_ENTITY) == own:
                    changes[CONF_PV_FORECAST_ENTITY] = None    # forecast off: do not point at a sensor that goes away
                # Optionally enter the own forecast in the field "PV forecast sensor" (fallback for the 24 h sum).
                link = enabled and user_input.get("pv_forecast_link")
                if not link:
                    changes[CONF_PV_LINK_PENDING] = None
                if link:
                    if own:
                        changes[CONF_PV_FORECAST_ENTITY] = own
                    else:
                        # First start: the sensor does not exist yet; it enters itself after the reload.
                        changes[CONF_PV_LINK_PENDING] = True
                return self._save({
                    **changes,
                    CONF_SOLAR_ENABLED: enabled,
                    CONF_PV_TILT: float(user_input.get(CONF_PV_TILT, DEFAULT_PV_TILT)),
                    CONF_PV_AZIMUTH: float(user_input.get(CONF_PV_AZIMUTH, DEFAULT_PV_AZIMUTH)),
                    CONF_USE_OPEN_METEO: bool(user_input.get(CONF_USE_OPEN_METEO)),
                    CONF_USE_FORECAST_SOLAR: bool(user_input.get(CONF_USE_FORECAST_SOLAR)),
                    CONF_SOLAR_NN: bool(user_input.get(CONF_SOLAR_NN, True)),
                })
        schema = vol.Schema({
            vol.Optional(CONF_SOLAR_ENABLED, default=cur.get(CONF_SOLAR_ENABLED, True)): cv.boolean,
            vol.Optional(CONF_PV_TILT, default=cur.get(CONF_PV_TILT, DEFAULT_PV_TILT)):
                vol.All(vol.Coerce(float), vol.Range(min=0, max=90)),
            vol.Optional(CONF_PV_AZIMUTH, default=cur.get(CONF_PV_AZIMUTH, DEFAULT_PV_AZIMUTH)):
                vol.All(vol.Coerce(float), vol.Range(min=-180, max=180)),
            vol.Optional(CONF_USE_OPEN_METEO, default=cur.get(CONF_USE_OPEN_METEO, True)): cv.boolean,
            vol.Optional(CONF_USE_FORECAST_SOLAR, default=cur.get(CONF_USE_FORECAST_SOLAR, True)): cv.boolean,
            vol.Optional(CONF_SOLAR_NN, default=cur.get(CONF_SOLAR_NN, True)): cv.boolean,
        })
        own = self._own_solar_entity()
        linked = cur.get(CONF_PV_FORECAST_ENTITY)
        if not (own and linked == own):
            # Ask whether the field "PV forecast sensor" should show the own forecast (default yes if empty).
            schema = schema.extend({vol.Optional("pv_forecast_link", default=not linked): cv.boolean})
        return self.async_show_form(step_id="solar", data_schema=schema, errors=errors,
                                    description_placeholders={"current": linked or "–"})

    async def async_step_solcast(self, user_input: dict[str, Any] | None = None):
        """Solcast step 1: API key (empty removes Solcast); the key is checked right away."""
        cur = self._current()
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = (user_input.get(CONF_SOLCAST_API_KEY) or "").strip()
            if not api_key and not user_input.get("solcast_remove"):
                # Empty field = keep the stored key (it is never shown again); with a key: choose the rooftop again.
                api_key = (cur.get(CONF_SOLCAST_API_KEY) or "").strip()
                if not api_key:
                    return self._save({})
            if user_input.get("solcast_remove"):
                changes = {CONF_SOLCAST_API_KEY: None, CONF_SOLCAST_SITE: None}
                if not (cur.get(CONF_USE_OPEN_METEO, True) or cur.get(CONF_USE_FORECAST_SOLAR, True)):
                    changes[CONF_SOLAR_ENABLED] = False    # no source left: switch the forecast off
                return self._save(changes)
            sites, err = await _solcast_sites(self.hass, api_key)
            if err:
                errors["base"] = err
            else:
                self._solcast_key, self._solcast_sites = api_key, sites
                return await self.async_step_solcast_site()
        # The stored key is not sent back to the browser.
        fields = {
            vol.Optional(CONF_SOLCAST_API_KEY):
                selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
        }
        if cur.get(CONF_SOLCAST_API_KEY):
            fields[vol.Optional("solcast_remove", default=False)] = cv.boolean
        schema = vol.Schema(fields)
        return self.async_show_form(step_id="solcast", data_schema=schema, errors=errors,
                                    description_placeholders={"url": "https://solcast.com.au/free-rooftop-solar-forecasting"})

    async def async_step_solcast_site(self, user_input: dict[str, Any] | None = None):
        """Solcast step 2: choose the rooftop site from the account's list."""
        if user_input is not None:
            # Adding a source means the forecast is wanted: switch it on as well.
            return self._save({CONF_SOLCAST_API_KEY: self._solcast_key, CONF_SOLCAST_SITE: user_input[CONF_SOLCAST_SITE],
                               CONF_SOLAR_ENABLED: True})
        options = [selector.SelectOptionDict(value=s["id"], label=s["label"]) for s in self._solcast_sites]
        current = self._current().get(CONF_SOLCAST_SITE)
        default = current if any(o["value"] == current for o in options) else options[0]["value"]
        schema = vol.Schema({
            vol.Required(CONF_SOLCAST_SITE, default=default):
                selector.SelectSelector(selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.LIST)),
        })
        return self.async_show_form(step_id="solcast_site", data_schema=schema)


async def _solcast_sites(hass, api_key: str) -> tuple[list[dict[str, str]], str | None]:
    """The rooftop sites of a Solcast account, or an error key.

    Uses the site list of the account (it does not use a forecast request).

    Returns:
        ([{"id", "label"}], None) or ([], "solcast_auth" | "solcast_connect" | "solcast_no_sites").
    """
    import asyncio

    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    try:
        session = async_get_clientsession(hass)
        async with asyncio.timeout(20):
            async with session.get("https://api.solcast.com.au/rooftop_sites?format=json",
                                   headers={"Authorization": f"Bearer {api_key}"},
                                   allow_redirects=False) as resp:
                if resp.status in (401, 403):
                    return [], "solcast_auth"
                if resp.status >= 300:
                    return [], "solcast_connect"
                # At most 1 MB: the site list is small; read in pieces.
                body, size = [], 0
                async for chunk in resp.content.iter_chunked(65536):
                    size += len(chunk)
                    if size > 1_000_000:
                        return [], "solcast_connect"
                    body.append(chunk)
        data = json.loads(b"".join(body))
    except Exception:  # network, timeout, invalid JSON
        return [], "solcast_connect"
    sites = []
    rows = data.get("sites") if isinstance(data, dict) else None
    for row in (rows if isinstance(rows, list) else [])[:100]:
        if not isinstance(row, dict):
            continue
        rid = row.get("resource_id")
        if not rid:
            continue
        name = row.get("name") or rid
        detail = []
        if row.get("capacity") is not None:
            detail.append(f"{row['capacity']} kW")
        if row.get("tilt") is not None:
            detail.append(f"{row['tilt']}°")
        if row.get("azimuth") is not None:
            detail.append(f"az {row['azimuth']}")
        sites.append({"id": str(rid), "label": f"{name} ({', '.join(detail)})" if detail else str(name)})
    return (sites, None) if sites else ([], "solcast_no_sites")
