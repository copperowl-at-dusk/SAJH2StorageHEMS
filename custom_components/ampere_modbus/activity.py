"""Activity log and energy-flow sensors for the overview card.

The overview card answers three questions: *when* was the battery charged or
discharged, *how* (power over time) and *why*.  The "when" and "how" come from
Home Assistant's history of the signed flow sensors defined here.  The "why"
comes from the activity log: every decision of grid charging and solar
shifting is recorded as an event with language-neutral text parts
(``i18n.msg``), so the card can show it in the viewer's language.

The log keeps 7 days and at most ``MAX_EVENTS`` events and survives restarts
(``.storage/ampere_modbus.activity.<entry>``).  Writing an event never raises:
the log is an aid for understanding, not part of the control path.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfPower
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_PV_NOMINAL_POWER_KW, DEFAULT_PV_NOMINAL_POWER_KW, DOMAIN
from .flows import signed_flows
from .i18n import render_all

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
KEEP = timedelta(days=7)        # events older than this are dropped
MAX_EVENTS = 600                # hard cap (a busy week has about 100)
SHOWN = timedelta(days=3)       # events passed to the card as attributes
SAVE_DELAY = 30                 # seconds; several events in a row are saved once

# Event sources, used by the card for colour and icon.
SRC_GRID = "grid"               # grid charging
SRC_SHIFT = "shift"             # solar charge shifting
SRC_SYSTEM = "system"           # restarts, resets, other systems


class ActivityLog:
    """Persistent list of decisions with their reasons."""

    def __init__(self, hass, entry_id: str) -> None:
        """Create an empty log; ``async_setup`` loads the stored events."""
        self.hass = hass
        self._store = Store(hass, STORE_VERSION, f"{DOMAIN}.activity.{entry_id}")
        self.events: list[dict[str, Any]] = []
        self._listeners: list[Callable[[], None]] = []

    async def async_setup(self) -> None:
        """Load stored events and note the start of Home Assistant."""
        data = await self._store.async_load() or {}
        events = data.get("events") if isinstance(data, dict) else None
        # Keep only well-formed entries; a damaged store must not break the start.
        self.events = [e for e in (events or []) if isinstance(e, dict) and isinstance(e.get("t"), str)
                       and isinstance(e.get("kind"), str)]
        self._trim()
        self.add(SRC_SYSTEM, "start")

    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        """Call ``cb`` after every new event; returns the function that removes it."""
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def add(self, src: str, kind: str, *parts: Any, **data: Any) -> None:
        """Record one event.

        Args:
            src: SRC_GRID, SRC_SHIFT or SRC_SYSTEM.
            kind: event kind (the card has an icon and a title per kind).
            parts: language-neutral reason parts (``i18n.msg``) or plain strings.
            data: numbers for the card (power, window, prices); JSON-serialisable.
        """
        try:
            event = {"t": dt_util.now().isoformat(timespec="seconds"), "src": src, "kind": kind}
            if parts:
                event["parts"] = [p for p in parts if p]
            if data:
                event["data"] = {k: v for k, v in data.items() if v is not None}
            self.events.append(event)
            self._trim()
            self._store.async_delay_save(lambda: {"events": self.events}, SAVE_DELAY)
            for cb in list(self._listeners):
                cb()
        except Exception:  # the log must never break a control step
            _LOGGER.debug("Activity event could not be recorded", exc_info=True)

    def _trim(self) -> None:
        """Drop events older than KEEP and keep at most MAX_EVENTS."""
        limit = dt_util.now() - KEEP
        kept = []
        for event in self.events:
            stamp = dt_util.parse_datetime(event["t"])
            if stamp is not None and stamp >= limit:
                kept.append(event)
        self.events = kept[-MAX_EVENTS:]

    def view(self) -> list[dict[str, Any]]:
        """Events of the last SHOWN period with texts in all languages (newest last)."""
        limit = dt_util.now() - SHOWN
        out = []
        for event in self.events:
            stamp = dt_util.parse_datetime(event["t"])
            if stamp is None or stamp < limit:
                continue
            item = {k: v for k, v in event.items() if k != "parts"}
            if event.get("parts"):
                item["texts"] = render_all(*event["parts"])
            out.append(item)
        return out

    async def async_unload(self) -> None:
        """Write pending events before the integration stops."""
        await self._store.async_save({"events": self.events})


def activity_for(hass, entry_id: str) -> Optional[ActivityLog]:
    """The activity log of a config entry, if it was set up."""
    return hass.data.get(DOMAIN, {}).get(entry_id, {}).get("activity")


class ActivitySensor(SensorEntity):
    """State: time of the latest event; attributes: events and entity ids for the card."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "activity"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:timeline-clock-outline"
    _unrecorded_attributes = frozenset({"events", "entities"})

    def __init__(self, log: ActivityLog, entry_id: str, device_info) -> None:
        """Set up the entity: log, unique id and device."""
        self.log = log
        self._entry_id = entry_id
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_activity"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Write the state whenever an event is recorded."""
        self.async_on_remove(self.log.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> Optional[datetime]:
        """Time of the latest event."""
        return dt_util.parse_datetime(self.log.events[-1]["t"]) if self.log.events else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Events plus the entity ids of flows, state of charge, plan and shift."""
        # The marker lets the overview card find this sensor without configuration.
        attrs: dict[str, Any] = {"ampere_activity": True, "events": self.log.view()}
        if self.hass is not None:
            reg = er.async_get(self.hass)
            ids = {}
            for key, unique in (("pv", "flow_pv"), ("battery", "flow_battery"), ("grid", "flow_grid"),
                                ("house", "flow_house"), ("soc", "battery_1_soc"), ("soc_alt", "batterypercent"),
                                ("plan", "gridcharge_plan"), ("shift", "shift_status"),
                                ("status", "devicestatus_raw"), ("battery_health", "battery_health")):
                eid = reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_{self._entry_id}_{unique}")
                if eid:
                    ids[key] = eid
            attrs["entities"] = ids
            # Installed PV power for the house card (share of lit modules).
            entry = self.hass.config_entries.async_get_entry(self._entry_id)
            kwp = (entry.data.get(CONF_PV_NOMINAL_POWER_KW) if entry else None) or DEFAULT_PV_NOMINAL_POWER_KW
            try:
                attrs["pv_kwp"] = float(kwp)
            except (TypeError, ValueError):
                attrs["pv_kwp"] = DEFAULT_PV_NOMINAL_POWER_KW
        return attrs


class FlowSensor(CoordinatorEntity, SensorEntity):
    """One signed energy flow in W (see ``signed_flows``); recorded for the history chart."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_suggested_display_precision = 0

    ICONS = {"pv": "mdi:solar-power-variant", "battery": "mdi:home-battery-outline",
             "grid": "mdi:transmission-tower", "house": "mdi:home-lightning-bolt-outline"}

    def __init__(self, hub, entry_id: str, device_info, key: str) -> None:
        """Set up the entity for one flow: ``pv``, ``battery``, ``grid`` or ``house``."""
        super().__init__(coordinator=hub)
        self._key = key
        self._attr_translation_key = f"flow_{key}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_flow_{key}"
        self._attr_device_info = device_info
        self._attr_icon = self.ICONS[key]

    @property
    def available(self) -> bool:
        """Available while the hub delivers data that contains this flow."""
        return bool(self.coordinator.last_update_success and self.native_value is not None)

    @property
    def native_value(self) -> Optional[float]:
        """Current signed power in W."""
        value = signed_flows(self.coordinator.data or {}).get(self._key)
        return round(value) if value is not None else None
