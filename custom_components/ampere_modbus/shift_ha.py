"""Solar-Ladeverschiebung in Home Assistant (Teil 2b).

Standard: nur planen. Mit dem Schalter „Solarverschiebung Steuerung“ (und
freigegebenem Schreiben) setzt die Integration während der Bremsphase die
Ladeleistungsgrenze der Batterie (0x364D) auf die Bremsleistung und stellt
danach den vorher gelesenen Wert wieder her – höchstens zwei Schreibvorgänge
am Tag. Beim Beenden von Home Assistant wird zurückgesetzt.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Callable, Optional

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BATTERY_NOMINAL_CAPACITY_KWH,
    CONF_INVERTER_NOMINAL_POWER_KW,
    CONF_PV_NOMINAL_POWER_KW,
    DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
    DEFAULT_INVERTER_NOMINAL_POWER_KW,
    DEFAULT_PV_NOMINAL_POWER_KW,
    DOMAIN,
)
from .shift import DayState, ShiftInput, ShiftResult, adapt_offset, mean_time, step

_LOGGER = logging.getLogger(__name__)

LIMIT_KEY = "bat_charge_power_limit"
SETTINGS = {"mode": "off", "active": False, "brake_kw": 1.0, "latest_release": 14.0, "export_limit_pct": 60.0}
LIMITS = {"brake_kw": (0.2, 6.0), "latest_release": (11.0, 16.0), "export_limit_pct": (30.0, 100.0)}
MODE_LABELS = {"off": "Aus", "auto": "Automatisch"}
NUMBERS = (
    ("brake_kw", "Solarverschiebung Bremsleistung", "kW", 0.2, 6.0, 0.1, "mdi:speedometer-slow"),
    ("latest_release", "Solarverschiebung späteste Freigabe", "h", 11.0, 16.0, 0.5, "mdi:clock-end"),
    ("export_limit_pct", "Solarverschiebung Einspeisegrenze", "%", 30.0, 100.0, 5.0, "mdi:transmission-tower-export"),
)


def _num(v: Any) -> Optional[float]:
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


class ShiftController:
    def __init__(self, hass: HomeAssistant, entry, hub, balance, gridcharge=None) -> None:
        self.hass, self.entry, self.hub, self.balance, self.gridcharge = hass, entry, hub, balance, gridcharge
        self.settings: dict[str, Any] = dict(SETTINGS)
        self.state: Optional[DayState] = None
        self.offset_min = 0
        self.history: list[dict[str, Any]] = []       # letzte Tage: Entscheidung und Freigabe
        self.saved_limit: Optional[float] = None   # gesetzt = Bremse aktiv (einzige Wahrheit)
        self.pending: list[dict[str, Any]] = []    # abgeschlossene Tage, deren Bilanz noch fehlt
        self._applied_pct: Optional[float] = None
        self.error: Optional[str] = None
        self.result = ShiftResult("off", "Solarverschiebung ist aus.")
        self._store = Store(hass, 1, f"{DOMAIN}.shift.{entry.entry_id}")
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list = []
        self._stop_unsub = None
        self._busy = False

    # ---------------------------------------------------------- Lebenszyklus
    async def async_setup(self) -> None:
        d = await self._store.async_load() or {}
        self.settings.update({k: v for k, v in (d.get("settings") or {}).items() if k in SETTINGS})
        self.offset_min = int(d.get("offset_min", 0))
        self.history = list(d.get("history") or [])[-14:]
        self.saved_limit = d.get("saved_limit")
        self.pending = list(d.get("pending") or [])
        if d.get("state"):
            self.state = DayState(**d["state"])
        self._unsubs.append(async_track_time_interval(self.hass, self._async_tick, timedelta(seconds=60)))
        self._stop_unsub = self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._async_on_stop)
        self.hass.async_create_task(self._async_tick())

    async def _async_on_stop(self, _e) -> None:
        self._stop_unsub = None
        if self.braking:
            await self._async_release_limit("Home Assistant wird beendet")

    async def async_unload(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()
        if self._stop_unsub:
            self._stop_unsub()
            self._stop_unsub = None
        if self.braking:
            await self._async_release_limit("Integration wird entladen")

    async def _async_save(self) -> None:
        await self._store.async_save({
            "settings": self.settings, "offset_min": self.offset_min, "history": self.history,
            "saved_limit": self.saved_limit, "pending": self.pending,
            "state": self.state.as_dict() if self.state else None,
        })

    @callback
    def async_add_listener(self, cb):
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    @property
    def braking(self) -> bool:
        return self.saved_limit is not None

    @property
    def write_allowed(self) -> bool:
        return bool(getattr(self.hub, "write_enabled", False))

    async def async_set(self, key: str, value: Any) -> None:
        if key == "mode" and value not in MODE_LABELS:
            raise ValueError(value)
        if key in LIMITS:
            lo, hi = LIMITS[key]
            value = max(lo, min(hi, float(value)))
        if key == "active":
            value = bool(value)
            if value and not self.write_allowed:
                raise PermissionError("Schreiben ist in den Optionen der Integration deaktiviert.")
            self.error = None
        self.settings[key] = value
        turned_off = (key == "mode" and value == "off") or (key == "active" and not value)
        st = self.state
        if turned_off and st and st.shift and not st.released_at:
            # Abschalten während der Bremse: Tag gilt als freigegeben (kein erneutes Bremsen heute)
            st.released_at = dt_util.now().isoformat()
            st.release_reason = "Modus aus" if key == "mode" else "Steuerung aus"
        await self._async_save()
        await self._async_tick()

    # ---------------------------------------------------------- Messwerte
    def _capacity(self) -> Optional[float]:
        d = self.hub.data or {}
        v, ah = _num(d.get("battery_1_voltage")), _num(d.get("battery_capacity_ah"))
        if v and ah:
            return round(v * ah / 1000.0, 1)
        return _num(self.entry.data.get(CONF_BATTERY_NOMINAL_CAPACITY_KWH, DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH))

    def _rated_w(self) -> float:
        r = _num((self.hub.data or {}).get("power_rated"))
        if r and r > 500:
            return r
        return (_num(self.entry.data.get(CONF_INVERTER_NOMINAL_POWER_KW, DEFAULT_INVERTER_NOMINAL_POWER_KW)) or 6.0) * 1000

    def _max_charge_kw(self) -> float:
        d = self.hub.data or {}
        amps, volt = _num(d.get("bms_charge_curr_limit")), _num(d.get("battery_1_voltage"))
        if amps and volt and amps * volt > 500:
            return min(self._rated_w(), amps * volt) / 1000.0
        return self._rated_w() / 1000.0

    def _export_w(self) -> float:
        d = self.hub.data or {}
        p = _num(d.get("gridpower")) or 0.0
        return abs(p) if d.get("gridflow") == 1 else 0.0   # 1 = Abgabe ins Netz

    def _pv_window(self):
        days = [x for x in (self.balance.days if self.balance else []) if not x.absent][-7:]
        return mean_time([x.pv_start for x in days]), mean_time([x.pv_end for x in days])

    # ---------------------------------------------------------- Takt
    async def _async_tick(self, *_: Any) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            now = dt_util.now()
            if self.state and self.state.day != now.date().isoformat():
                self._close_day()
            if self.pending:
                self._learn_pending(now.date())
            d = self.hub.data or {}
            pv_kw = _num(self.entry.data.get(CONF_PV_NOMINAL_POWER_KW, DEFAULT_PV_NOMINAL_POWER_KW)) or 8.0
            start, end = self._pv_window()
            gc = self.gridcharge
            self.result = step(ShiftInput(
                now=now, mode=self.settings["mode"], balance=(self.balance.info if self.balance else {}),
                pv_start=start, pv_end=end, soc=_num(d.get("battery_1_soc") or d.get("batterypercent")),
                capacity_kwh=self._capacity(), max_charge_kw=self._max_charge_kw(),
                pv_w=_num(d.get("totalpvpower")) or 0.0, export_w=self._export_w(),
                export_limit_w=pv_kw * 1000 * float(self.settings["export_limit_pct"]) / 100.0,
                latest_release=float(self.settings["latest_release"]), offset_min=self.offset_min,
                grid_charging=bool(gc and gc.result.charging_now and gc.settings.get("active")),
            ), self.state)
            self.state = self.result.state
            await self._async_apply()
            await self._async_save()
        finally:
            self._busy = False
            self._notify()

    def _close_day(self) -> None:
        """Vortag abschließen; Lernen, sobald seine Tagesbilanz vorliegt."""
        st = self.state
        self.pending.append({"day": st.day, "shift": st.shift, "braked": st.braked, "release_at": st.release_at,
                             "released_at": st.released_at, "release_reason": st.release_reason})
        self.pending = self.pending[-3:]
        self.state = None

    def _learn_pending(self, today) -> None:
        keep = []
        for item in self.pending:
            match = next((x for x in (self.balance.days if self.balance else []) if x.day == item["day"]), None)
            age = (today - dt_util.parse_date(item["day"])).days
            if match is None and age <= 2:
                keep.append(item)
                continue
            if match is None:
                why = "keine Tagesbilanz für den Tag"
            elif not item["braked"]:
                why = "nicht gebremst – Versatz unverändert"
            elif item["release_reason"] not in (None, "Freigabezeit erreicht"):
                why = f"vorzeitig freigegeben ({item['release_reason']}) – Versatz unverändert"
            else:
                self.offset_min, why = adapt_offset(self.offset_min, True, match.full_time, match.pv_end)
            self.history.append({**item, "full_time": match.full_time if match else None,
                                 "offset_after": self.offset_min, "learning": why})
        self.pending = keep
        self.history = self.history[-14:]

    def _brake_pct(self) -> float:
        return round(min(100.0, max(1.0, float(self.settings["brake_kw"]) * 1000 / self._rated_w() * 100)), 1)

    async def _async_apply(self) -> None:
        st = self.result.state
        if self.result.status == "no_data" and self.braking:
            return      # z. B. kurz nach dem Start, Lernmodell noch nicht geladen: Zustand halten
        want = bool(self.result.want_brake and self.settings["active"] and self.settings["mode"] == "auto"
                    and not (st and st.skip))
        if want and (not self.braking or self._applied_pct != self._brake_pct()):
            await self._async_brake()
        elif not want and self.braking:
            await self._async_release_limit((st.release_reason if st else None) or "Bremsphase beendet")

    async def _async_brake(self) -> None:
        if not self.write_allowed:
            self.error = "Schreiben ist in den Optionen deaktiviert."
            return
        pct = self._brake_pct()
        st = self.result.state
        try:
            if self.saved_limit is None:
                fresh = await self.hub.async_read_values([LIMIT_KEY])
                current = _num(fresh.get(LIMIT_KEY))
                if current is not None and current <= pct:
                    if st:
                        st.skip = True
                    self.error = f"Ladeleistungsgrenze steht schon auf {current:.0f} % – heute keine Bremse nötig."
                    return
                self.saved_limit = current if current is not None else 110.0
                await self._async_save()      # vor dem Schreiben sichern
            await self.hub.async_write_value(LIMIT_KEY, pct)
            self._applied_pct = pct
            if st:
                st.braked = True
            self.error = None
            _LOGGER.info("Solarverschiebung: Ladeleistungsgrenze %s %% (vorher %s %%)", pct, self.saved_limit)
        except Exception as err:
            self.error = f"Bremse konnte nicht gesetzt werden: {err}"
            _LOGGER.warning("Solarverschiebung: %s", err)

    async def _async_release_limit(self, reason: Optional[str]) -> None:
        if self.saved_limit is None:
            return
        if not self.write_allowed:
            self.error = (f"Ladeleistungsgrenze ist noch gedrosselt (vorher {self.saved_limit:.0f} %) – "
                          "bitte Schreiben erlauben, dann wird sie zurückgesetzt.")
            return
        try:
            await self.hub.async_write_value(LIMIT_KEY, self.saved_limit)
            _LOGGER.info("Solarverschiebung: Ladeleistungsgrenze zurück auf %s %% (%s)", self.saved_limit, reason)
            self.saved_limit = None
            self._applied_pct = None
            await self._async_save()
        except Exception as err:
            self.error = f"Zurücksetzen der Ladeleistungsgrenze fehlgeschlagen: {err}"
            _LOGGER.warning("Solarverschiebung: %s", err)

    # ---------------------------------------------------------- Anzeige
    def attributes(self) -> dict[str, Any]:
        r = self.result
        w = r.window
        st = r.state
        return {
            "ampere_shift": True,
            "mode": self.settings["mode"], "active": self.settings["active"], "write_allowed": self.write_allowed,
            "message": r.message, "error": self.error, "braking": self.braking,
            "pv_start": w[0].isoformat() if w else None, "pv_end": w[1].isoformat() if w else None,
            "release_at": r.release_at.isoformat() if r.release_at else None,
            "released_at": st.released_at if st else None, "release_reason": st.release_reason if st else None,
            "shift_today": st.shift if st else None, "decided": st.decided if st else None,
            "offset_min": self.offset_min, "brake_kw": self.settings["brake_kw"],
            "latest_release": self.settings["latest_release"], "export_limit_pct": self.settings["export_limit_pct"],
            "checks": r.checks, "history": self.history[-7:],
            "day_type": (self.balance.info.get("type") if self.balance else None),
        }


# ---------------------------------------------------------------- Entitäten
class _Base:
    _attr_should_poll = False

    def _init(self, ctl, entry_id, platform_name, device_info, key, name, icon) -> None:
        self.ctl = ctl
        self._attr_name = f"{platform_name} {name}"
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_shift_{key}"
        self._attr_device_info = device_info
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.ctl.async_add_listener(self.async_write_ha_state))

    async def _set(self, key, value) -> None:
        try:
            await self.ctl.async_set(key, value)
        except (PermissionError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err


class ShiftModeSelect(_Base, SelectEntity):
    _attr_options = list(MODE_LABELS.values())

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        self._init(ctl, entry_id, platform_name, device_info, "mode", "Solarverschiebung Modus", "mdi:sun-clock")

    @property
    def current_option(self) -> str:
        return MODE_LABELS.get(self.ctl.settings["mode"], "Aus")

    async def async_select_option(self, option: str) -> None:
        await self._set("mode", {v: k for k, v in MODE_LABELS.items()}[option])


class ShiftActiveSwitch(_Base, SwitchEntity):
    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        self._init(ctl, entry_id, platform_name, device_info, "active", "Solarverschiebung Steuerung", "mdi:shield-sun")

    @property
    def is_on(self) -> bool:
        return bool(self.ctl.settings["active"])

    async def async_turn_on(self, **kw) -> None:
        await self._set("active", True)

    async def async_turn_off(self, **kw) -> None:
        await self._set("active", False)


class ShiftNumber(_Base, NumberEntity):
    _attr_mode = NumberMode.SLIDER

    def __init__(self, ctl, entry_id, platform_name, device_info, spec) -> None:
        key, name, unit, lo, hi, stp, icon = spec
        self._init(ctl, entry_id, platform_name, device_info, key, name, icon)
        self._key = key
        self._attr_native_unit_of_measurement = unit
        self._attr_native_min_value, self._attr_native_max_value, self._attr_native_step = lo, hi, stp

    @property
    def native_value(self) -> float:
        return float(self.ctl.settings[self._key])

    async def async_set_native_value(self, value: float) -> None:
        await self._set(self._key, value)


class ShiftSensor(_Base, SensorEntity):
    """Zustand: off | no_data | waiting_pv | not_today | braking | released | done."""

    _unrecorded_attributes = frozenset({"history", "checks", "message", "entities"})

    def __init__(self, ctl, entry_id, platform_name, device_info) -> None:
        self._init(ctl, entry_id, platform_name, device_info, "status", "Solarverschiebung", "mdi:sun-clock-outline")
        self._entry_id = entry_id

    @property
    def native_value(self) -> str:
        return self.ctl.result.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs = self.ctl.attributes()
        if self.hass is not None:
            reg = er.async_get(self.hass)
            ids = {}
            for key, domain in (("mode", "select"), ("active", "switch"), *((n[0], "number") for n in NUMBERS)):
                eid = reg.async_get_entity_id(domain, DOMAIN, f"{DOMAIN}_{self._entry_id}_shift_{key}")
                if eid:
                    ids[key] = eid
            attrs["entities"] = ids
        return attrs
