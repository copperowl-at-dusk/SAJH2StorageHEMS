"""The SAJ H2 Modbus integration (SAJ H2 Storage HEMS).

Setup order per config entry: hub (Modbus polling) → forecast input → daily
balance → backup reserve → grid charging → solar shift → entity platforms.
Every feature after the hub is optional: if it fails, the integration still
runs with the hub's sensors.  The dashboard cards are served from ``www/`` and
registered as dashboard resources.
"""

from __future__ import annotations

import re

import logging
from pathlib import Path
from typing import Any

import homeassistant.helpers.config_validation as cv
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT, CONF_SCAN_INTERVAL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_ABSENCE_CALENDAR,
    CONF_EXTRA_CALENDAR,
    CONF_SOLAR_ENABLED,
    CONF_EXPERT_PW_HASH,
    CONF_EXPERT_WRITE,
    CONF_EXTENDED_READ,
    CONF_UNIT,
    CONF_WRITE_ENABLED,
    DEFAULT_EXPERT_WRITE,
    DEFAULT_EXTENDED_READ,
    DEFAULT_WRITE_ENABLED,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UNIT,
    DOMAIN,
)
from .forecast_ha import ForecastInput, async_register_services
from .dashboard_setup import async_register_dashboard_service, async_sync_dashboard
from .gridcharge import GridChargeController
from .reserve_ha import ReserveModel
from .balance_ha import BalanceModel
from .shift_ha import ShiftController
from .hub import SajModbusHub

_LOGGER = logging.getLogger(__name__)

# Set up only through the setup wizard.  A leftover YAML entry is reported as a repair issue
# with a link to the wizard instead of being silently ignored.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Entity platforms set up for every config entry.
PLATFORMS: list[str] = ["sensor", "binary_sensor", "number", "select", "switch", "time", "button"]


# Dashboard cards shipped with the integration.
WWW = Path(__file__).parent / "www"
CARDS = ("saj-battery-card.js", "saj-grid-charge-card.js", "saj-clock-card.js", "saj-balance-card.js",
         "saj-shift-card.js", "saj-overview-card.js", "saj-solar-card.js", "saj-house-card.js", "saj-wall-card.js",
         "saj-expert-card.js", "saj-signal-card.js")
# Card files up to 3.8.0; their resource entries are replaced by the new files (which also define the old tags).
OLD_CARDS = tuple("ampere-" + n[len("saj-"):] for n in CARDS if n not in ("saj-expert-card.js", "saj-signal-card.js"))
CARD_URL = f"/{DOMAIN}/saj-battery-card.js"


async def _async_lovelace_resources(hass: HomeAssistant, urls: list[str]) -> bool:
    """Add the cards as dashboard resources (type JavaScript module).

    Since about Home Assistant 2026.8, cards loaded through extra_module_url are
    sometimes defined too early and then do not appear ("Custom element
    doesn't exist").  The frontend loads resources reliably.  Existing entries
    (also ones created by hand) are only updated.  Returns False if resources
    cannot be managed (dashboards in YAML mode).
    """
    # The lovelace data moved to a typed key in newer Home Assistant versions.
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA

        ll = hass.data.get(LOVELACE_DATA)
    except ImportError:
        ll = hass.data.get("lovelace")
    # Only the storage mode can be changed from code.
    resources = getattr(ll, "resources", None)
    if resources is None or getattr(ll, "resource_mode", "storage") != "storage" \
            or not hasattr(resources, "async_create_item"):
        return False
    if not getattr(resources, "loaded", True):
        await resources.async_load()
        resources.loaded = True
    # Entries of the card files up to 3.8.0 are removed (the new files define the old tags too).
    old = {f"/{DOMAIN}/{n}" for n in OLD_CARDS}
    for item in list(resources.async_items()):
        if str(item.get("url", "")).split("?")[0] in old:
            await resources.async_delete_item(item["id"])
            _LOGGER.info("Removed old dashboard resource %s", item.get("url"))
    # One entry per card; the ?v= query changes with the file and busts the cache.
    for url in urls:
        base = url.split("?")[0]
        items = [i for i in resources.async_items() if str(i.get("url", "")).split("?")[0] == base]
        if not items:
            await resources.async_create_item({"res_type": "module", "url": url})
            _LOGGER.info("Added dashboard resource %s", url)
            continue
        first, *dupes = items
        if first.get("url") != url or first.get("type") != "module":
            await resources.async_update_item(first["id"], {"res_type": "module", "url": url})
        for d in dupes:  # remove duplicate entries
            await resources.async_delete_item(d["id"])
    return True


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the dashboard cards and make the frontend load them (no manual step needed)."""
    if getattr(hass, "http", None) is None or hass.data.get(f"{DOMAIN}_card_registered"):
        return
    # Serve the files; the modification time is the cache-busting version.
    try:
        from homeassistant.components.http import StaticPathConfig

        files = [(f"/{DOMAIN}/{n}", WWW / n) for n in CARDS]
        mtimes = await hass.async_add_executor_job(
            lambda: [int(p.stat().st_mtime) for _, p in files]
        )
        await hass.http.async_register_static_paths(
            [StaticPathConfig(url, str(path), True) for url, path in files]
            # Old file names up to 3.8.0 (resources added by hand, YAML dashboards) serve the new files.
            + [StaticPathConfig(f"/{DOMAIN}/{o}", str(WWW / n), True) for o, n in zip(OLD_CARDS, CARDS)]
            # User guide in three languages, opened by the ? button of the cards.
            + [StaticPathConfig(f"/{DOMAIN}/help", str(WWW / "help"), False)]
        )
        hass.data[f"{DOMAIN}_card_registered"] = True
        urls = [f"{url}?v={mtime}" for (url, _), mtime in zip(files, mtimes)]
    except Exception:  # cards are optional, the integration runs without them
        _LOGGER.warning("Could not serve the dashboard cards.", exc_info=True)
        return

    try:
        if await _async_lovelace_resources(hass, urls):
            return
    except Exception:
        _LOGGER.warning("Could not add the dashboard cards as dashboard resources.", exc_info=True)

    # Fallback (dashboards in YAML mode): load through extra_module_url
    from homeassistant.components.frontend import add_extra_js_url

    for url in urls:
        add_extra_js_url(hass, url)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up the SAJ H2 Modbus component."""
    hass.data.setdefault(DOMAIN, {})
    await _async_register_card(hass)
    async_register_services(hass)
    async_register_dashboard_service(hass)
    from .expert_ha import async_register_expert_services

    async_register_expert_services(hass)
    return True


def _clamp_int(value, default: int, lo: int, hi: int) -> int:
    """Whole number within lo … hi; the default for missing or broken values."""
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up an SAJ H2 Modbus config entry."""
    hass.data.setdefault(DOMAIN, {})

    # Connection settings from the config entry.
    host = entry.data[CONF_HOST]
    name = entry.data.get(CONF_NAME, DEFAULT_NAME)
    port = entry.data[CONF_PORT]
    # Stored values are checked again (old entries or an edited store).
    unit = _clamp_int(entry.data.get(CONF_UNIT), DEFAULT_UNIT, 0, 247)
    scan_interval = _clamp_int(entry.data.get(CONF_SCAN_INTERVAL), DEFAULT_SCAN_INTERVAL, 5, 300)

    _LOGGER.debug(
        "Setting up %s entry '%s' (%s:%s, unit=%s, scan_interval=%ss) with platforms: %s",
        DOMAIN,
        name,
        host,
        port,
        unit,
        scan_interval,
        PLATFORMS,
    )

    # The hub polls the inverter and performs every write.
    hub = SajModbusHub(
        hass,
        name,
        host,
        port,
        unit,
        scan_interval,
        write_enabled=entry.data.get(CONF_WRITE_ENABLED, DEFAULT_WRITE_ENABLED),
        expert_enabled=entry.data.get(CONF_EXPERT_WRITE, DEFAULT_EXPERT_WRITE),
        extended_read=entry.data.get(CONF_EXTENDED_READ, DEFAULT_EXTENDED_READ),
        config_entry=entry,
        expert_hash=entry.data.get(CONF_EXPERT_PW_HASH),
    )

    # Store by entry_id, not by name. Names are user-visible and may collide or be changed.
    hass.data[DOMAIN][entry.entry_id] = {
        "hub": hub,
        "name": name,
    }

    # Without a first successful poll Home Assistant retries the entry later.
    try:
        await hub.async_config_entry_first_refresh()
    except Exception as err:
        await _async_shutdown_hub(hub)
        _remove_entry_data(hass, entry)

        _LOGGER.warning(
            "Initial refresh failed for %s entry '%s' at %s:%s. Entry will be retried.",
            DOMAIN,
            name,
            host,
            port,
            exc_info=True,
        )
        raise ConfigEntryNotReady(
            f"Initial Modbus refresh failed for {name} at {host}:{port}"
        ) from err

    # Optional features; each one only logs a warning if it fails.
    # The activity log comes first: the controllers record their decisions in it.
    from .activity import ActivityLog

    activity = ActivityLog(hass, entry.entry_id)
    try:
        await activity.async_setup()
        hass.data[DOMAIN][entry.entry_id]["activity"] = activity
        from .activity import async_register_ws as _activity_ws
        _activity_ws(hass)
    except Exception:  # the activity log is optional
        _LOGGER.warning("Activity log could not be set up.", exc_info=True)

    forecast = ForecastInput(hass, entry.entry_id)
    try:
        await forecast.async_setup()
        hass.data[DOMAIN][entry.entry_id]["forecast"] = forecast
    except Exception:  # the forecast input is optional
        _LOGGER.warning("Forecast input could not be set up.", exc_info=True)

    # Own solar forecast (optional, off by default): feeds the forecast interface.
    if entry.data.get(CONF_SOLAR_ENABLED):
        from .solar_ha import SolarForecast

        solar = SolarForecast(hass, entry, hub, forecast)
        try:
            await solar.async_setup()
            hass.data[DOMAIN][entry.entry_id]["solar"] = solar
            from .solar_ha import async_register_ws
            async_register_ws(hass)
        except Exception:  # the solar forecast is optional
            _LOGGER.warning("Solar forecast could not be set up.", exc_info=True)

    balance = BalanceModel(hass, entry.entry_id, entry.data.get(CONF_ABSENCE_CALENDAR),
                           entry.data.get(CONF_EXTRA_CALENDAR))
    try:
        await balance.async_setup()
        hass.data[DOMAIN][entry.entry_id]["balance"] = balance
    except Exception:  # the learning model is optional
        _LOGGER.warning("Daily balance model could not be set up.", exc_info=True)

    reserve = ReserveModel(hass, entry, hub, forecast, balance)
    try:
        await reserve.async_setup()
        hass.data[DOMAIN][entry.entry_id]["reserve"] = reserve
    except Exception:  # the reserve display is optional
        _LOGGER.warning("Backup reserve model could not be set up.", exc_info=True)

    # Shadow balance of the battery (grid and PV energy apart; information only, R07).
    from .mispel_ha import ShadowBalanceModel

    shadow = ShadowBalanceModel(hass, entry, hub)
    try:
        await shadow.async_setup()
        hass.data[DOMAIN][entry.entry_id]["shadow"] = shadow
    except Exception:  # the shadow balance is optional
        _LOGGER.warning("Shadow balance could not be set up.", exc_info=True)

    gridcharge = GridChargeController(hass, entry, hub, forecast)
    try:
        await gridcharge.async_setup()
        hass.data[DOMAIN][entry.entry_id]["gridcharge"] = gridcharge
    except Exception:  # grid charging is optional
        _LOGGER.warning("Grid charging could not be set up.", exc_info=True)

    # Own price forecast beyond the known prices (R05); acts on charging only when switched on and proven.
    if "gridcharge" in hass.data[DOMAIN][entry.entry_id]:
        from .price_ha import PriceForecastModel

        prices = PriceForecastModel(hass, entry, gridcharge)
        try:
            await prices.async_setup()
            hass.data[DOMAIN][entry.entry_id]["prices"] = prices
        except Exception:  # the price forecast is optional
            _LOGGER.warning("Price forecast could not be set up.", exc_info=True)

    shift = ShiftController(hass, entry, hub, balance, gridcharge)
    try:
        await shift.async_setup()
        hass.data[DOMAIN][entry.entry_id]["shift"] = shift
    except Exception:  # solar shifting is optional
        _LOGGER.warning("Solar charge shifting could not be set up.", exc_info=True)

    # Signal archive (actual values, forecasts and states per quarter hour) for the signal card.
    from .signals_ha import SignalRecorder, async_register_ws as _signals_ws

    signals = SignalRecorder(hass, entry, hub)
    try:
        await signals.async_setup()
        hass.data[DOMAIN][entry.entry_id]["signals"] = signals
        _signals_ws(hass)
    except Exception:  # the signal archive is optional
        _LOGGER.warning("Signal archive could not be set up.", exc_info=True)

    # Expert settings are shown only with expert mode (they start disabled; enable or hide them now).
    try:
        _sync_expert_entities(hass, entry, bool(entry.data.get(CONF_EXPERT_WRITE, DEFAULT_EXPERT_WRITE)))
        _enable_view_entities(hass, entry)
    except Exception:  # noqa: BLE001 - visibility only
        _LOGGER.debug("Expert entities could not be synced", exc_info=True)

    # Entities last, so they find all controllers in hass.data.
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        # Undo everything; the controllers restore inverter settings they changed.
        await shift.async_unload()
        await gridcharge.async_unload()
        # Solar, reserve and activity log hold timers, a hub listener and pending saves: release them too.
        for model in (hass.data[DOMAIN][entry.entry_id].get("solar"), reserve,
                      hass.data[DOMAIN][entry.entry_id].get("shadow"),
                      hass.data[DOMAIN][entry.entry_id].get("prices"),
                      hass.data[DOMAIN][entry.entry_id].get("signals"),
                      hass.data[DOMAIN][entry.entry_id].get("activity")):
            if model is not None:
                try:
                    await model.async_unload()
                except Exception:  # noqa: BLE001 - cleanup must go on
                    _LOGGER.debug("Cleanup after failed setup", exc_info=True)
        forecast.async_unload()
        balance.async_unload()
        await _async_shutdown_hub(hub)
        _remove_entry_data(hass, entry)

        _LOGGER.exception(
            "Failed to set up platforms for %s entry '%s'.", DOMAIN, name
        )
        raise

    entry.async_on_unload(entry.add_update_listener(async_update_options))

    # Upgrade hint: configuration that still uses the old German mode texts.
    from .legacy import async_check_legacy_options

    hass.async_create_task(async_check_legacy_options(hass, entry.entry_id))
    # Own dashboard "PV-Anlage" (created once, never overwriting changes made by hand).
    hass.async_create_task(async_sync_dashboard(hass))

    return True


def _expert_unique_ids(entry_id: str) -> list[str]:
    """Unique-id prefixes of the control entities of expert registers."""
    from .registers import CONTROL_BY_KEY

    keys = [k for k, r in CONTROL_BY_KEY.items() if r.tier == "expert" and r.writable]
    keys.append("cmd_clear_faults_1")          # "Clear fault history" button (expert only)
    return [f"{DOMAIN}_{entry_id}_{pk}_{k}" for k in keys for pk in ("number", "select", "time", "button", "switch")]


def _enable_view_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Enable the read-only sensors the expert dashboard shows (battery limits, off-grid), if the integration
    disabled them earlier; an entity the user disabled stays disabled."""
    from homeassistant.helpers import entity_registry as er

    from .registers import EXPERT_VIEW_KEYS

    reg = er.async_get(hass)
    wanted = {f"{DOMAIN}_{entry.entry_id}_reg_{k}" for k in EXPERT_VIEW_KEYS}
    for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
        if ent.unique_id in wanted and ent.disabled_by is er.RegistryEntryDisabler.INTEGRATION:
            reg.async_update_entity(ent.entity_id, disabled_by=None)


def _sync_expert_entities(hass: HomeAssistant, entry: ConfigEntry, expert_on: bool) -> None:
    """Enable the expert entities with expert mode, hide them again without it.

    Only entries the integration disabled are touched; an entity the user disabled stays disabled.
    """
    from homeassistant.helpers import entity_registry as er

    reg = er.async_get(hass)
    prefixes = _expert_unique_ids(entry.entry_id)
    for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
        uid = ent.unique_id or ""
        if not any(uid == p or re.fullmatch(re.escape(p) + r"_-?\d+", uid) for p in prefixes):
            continue
        if expert_on and ent.disabled_by is er.RegistryEntryDisabler.INTEGRATION:
            reg.async_update_entity(ent.entity_id, disabled_by=None)
        elif not expert_on and ent.disabled_by is None:
            reg.async_update_entity(ent.entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION)


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle config entry update.

    Reload the entry so changed options/data are applied consistently.
    """
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an SAJ H2 Modbus config entry."""
    hub = _get_hub(hass, entry)
    # Controllers first: they restore inverter values they changed (needs the hub).
    shift = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("shift")
    if shift is not None:
        await shift.async_unload()
    gridcharge = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("gridcharge")
    if gridcharge is not None:
        await gridcharge.async_unload()
    forecast = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("forecast")
    if forecast is not None:
        forecast.async_unload()
    balance = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("balance")
    if balance is not None:
        balance.async_unload()
    solar = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("solar")
    if solar is not None:
        await solar.async_unload()
    reserve = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("reserve")
    if reserve is not None:
        await reserve.async_unload()
    shadow = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("shadow")
    if shadow is not None:
        await shadow.async_unload()
    prices = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("prices")
    if prices is not None:
        await prices.async_unload()
    signals = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("signals")
    if signals is not None:
        await signals.async_unload()
    # Last: the controllers above may have recorded a final event.
    activity = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get("activity")
    if activity is not None:
        await activity.async_unload()

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if not unload_ok:
        _LOGGER.warning(
            "Could not unload all platforms for %s entry '%s'. Keeping hub data.",
            DOMAIN,
            entry.title or entry.data.get(CONF_NAME, DEFAULT_NAME),
        )
        return False

    if hub:
        await _async_shutdown_hub(hub)

    _remove_entry_data(hass, entry)
    # Without a loaded system the dashboard leaves the sidebar (its layout stays saved).
    await async_sync_dashboard(hass)

    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle removal of an SAJ H2 Modbus config entry.

    This is called when the config entry is removed from Home Assistant.
    It makes sure that the Modbus hub is shut down and stale runtime data is
    removed from hass.data.
    """
    hub = _get_hub(hass, entry)

    if hub:
        await _async_shutdown_hub(hub)

    _remove_entry_data(hass, entry)

    _LOGGER.debug(
        "Removed %s config entry '%s'.",
        DOMAIN,
        entry.title or entry.data.get(CONF_NAME, DEFAULT_NAME),
    )


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Allow Home Assistant to remove stale devices for this config entry.

    This integration creates devices from entity device_info. If an older device
    remains in the device registry after device_info changes or sensor
    consolidation, Home Assistant asks this hook whether the device may be
    removed. Returning True allows removal from the UI.
    """
    _LOGGER.debug(
        "Allowing removal of device '%s' for %s entry '%s'.",
        device_entry.name_by_user or device_entry.name or device_entry.id,
        DOMAIN,
        entry.title or entry.data.get(CONF_NAME, DEFAULT_NAME),
    )
    return True


def _get_hub(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> SajModbusHub | None:
    """Return the hub for a config entry, if available."""
    hub_data = hass.data.get(DOMAIN, {}).get(entry.entry_id)

    if not hub_data:
        return None

    hub = hub_data.get("hub")

    if isinstance(hub, SajModbusHub):
        return hub

    return None


def _remove_entry_data(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove runtime data for one config entry and clean empty domain data."""
    hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)

    if not hass.data.get(DOMAIN):
        hass.data.pop(DOMAIN, None)


async def _async_shutdown_hub(hub: SajModbusHub) -> None:
    """Shutdown the hub safely during setup failure, unload or removal."""
    try:
        shutdown = getattr(hub, "async_shutdown", None)
        if shutdown:
            await shutdown()
        else:
            await hub.close()
    except Exception:
        _LOGGER.warning("Error while shutting down SAJ Modbus hub.", exc_info=True)
