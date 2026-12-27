"""Netzladen: Preise holen, Plan rechnen und – nur wenn freigegeben – umsetzen.

Preise: Aktion ``tibber.get_prices`` der Tibber-Integration von Home Assistant
(Gesamtpreis inkl. Steuern in €/kWh, Stunden oder Viertelstunden).

Umsetzung am Wechselrichter (nur mit Schalter „Netzladen Steuerung“ und
freigegebenem Schreibzugriff):
- Ladefenster 7 (0x3618–0x361A) = laufender Block (hh:mm), nur der heutige
  Wochentag, Leistung in % der Nennleistung
- Freigabebit 6 in 0x3604, außerhalb der Fenster Eigenverbrauch (0x365F = 1),
  Betriebsart Zeitsteuerung (0x3647 = 1)
- nach dem Block bzw. bei Erreichen des Ziels: Bit 6 löschen, Betriebsart
  und 0x365F auf die vorher gelesenen Werte zurücksetzen.

Vor jedem Eingriff und Rücksetzen werden 0x3604, 0x3647 und 0x365F frisch
gelesen. Fällt Home Assistant mitten im Block aus, endet das Fenster zur
geschriebenen Uhrzeit und gilt nur heute; danach arbeitet der Wechselrichter in
der Zeitsteuerung mit Eigenverbrauch außerhalb der Fenster weiter (wirkt wie
Eigenverbrauch). Beim Beenden von Home Assistant wird zurückgesetzt.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BATTERY_NOMINAL_CAPACITY_KWH,
    CONF_INVERTER_NOMINAL_POWER_KW,
    CONF_PV_FORECAST_ENTITY,
    CONF_TIBBER_HOME,
    DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH,
    DEFAULT_INVERTER_NOMINAL_POWER_KW,
    DOMAIN,
)
from .gridcharge_plan import PlanInput, PlanResult, plan, slots_from_entries, write_window

_LOGGER = logging.getLogger(__name__)

SLOT = 7                      # eigenes Ladefenster, Fenster 1–6 bleiben unberührt
SLOT_BIT = 1 << (SLOT - 1)
TICK = timedelta(seconds=60)
PRICE_REFRESH = timedelta(minutes=15)
ERROR_PAUSE = timedelta(minutes=5)
CLOCK_TOLERANCE = timedelta(minutes=3)
PRICE_RETRY = timedelta(minutes=1)
REENGAGE_SOC = 3.0            # % – Hysterese gegen Ein/Aus am Ziel
RESTORABLE_MODES = (0, 1, 2, 3)
FRESH_KEYS = ["charge_slot_enable", "app_mode", "tou_outside_mode"]

SETTINGS_DEFAULTS: dict[str, Any] = {
    "mode": "off",          # off | limit | auto
    "active": False,        # False = nur planen, nichts schreiben
    "price_limit": 22.0,    # ct/kWh
    "target_soc": 80.0,     # %
    "charge_kw": 3.0,
    "min_spread": 5.0,      # ct/kWh
    "efficiency": 90.0,     # %
    "pv_credit": 50.0,      # %
    "price_offset": 0.0,    # ct/kWh Zuschlag auf den Tibber-Preis
}
SETTINGS_LIMITS: dict[str, tuple[float, float]] = {
    "price_limit": (-20.0, 100.0),
    "target_soc": (10.0, 100.0),
    "charge_kw": (0.5, 20.0),
    "min_spread": (0.0, 30.0),
    "efficiency": (60.0, 100.0),
    "pv_credit": (0.0, 100.0),
    "price_offset": (-20.0, 40.0),
}


def _num(v: Any) -> Optional[float]:
    try:
        return None if v in (None, "", "unknown", "unavailable") else float(v)
    except (TypeError, ValueError):
        return None


class GridChargeController:
    def __init__(self, hass: HomeAssistant, entry, hub, forecast=None) -> None:
        self.hass = hass
        self.forecast = forecast
        self.entry = entry
        self.hub = hub
        self.settings: dict[str, Any] = dict(SETTINGS_DEFAULTS)
        self._store = Store(hass, 1, f"{DOMAIN}.gridcharge.{entry.entry_id}")
        self._saved: Optional[dict[str, int]] = None   # Werte vor dem Eingriff
        self._applied: Optional[tuple[str, str, int]] = None
        self._applied_until: Optional[datetime] = None
        self._written: dict[str, int] = {}
        self._pending = False
        self._stop_unsub: Optional[CALLBACK_TYPE] = None
        self._entries: list[dict[str, Any]] = []
        self._prices_at: Optional[datetime] = None
        self._price_error: Optional[str] = None
        self._control_error: Optional[str] = None
        self._pause_until: Optional[datetime] = None
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._busy = False
        self._clock_raw = None
        self._clock_seen = None
        self.price_home = None
        self.result: PlanResult = plan(PlanInput(now=dt_util.now(), slots=[]))
        self.slots = []

    # ---------------------------------------------------------- Lebenszyklus
    async def async_setup(self) -> None:
        stored = await self._store.async_load() or {}
        for k, v in (stored.get("settings") or {}).items():
            if k in self.settings:
                self.settings[k] = v
        self._saved = stored.get("saved")
        self._unsubs.append(async_track_time_interval(self.hass, self._async_tick, TICK))
        self._stop_unsub = self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._async_on_stop)
        self.hass.async_create_task(self._async_tick())

    async def _async_on_stop(self, _event: Event) -> None:
        self._stop_unsub = None
        if self._applied or self._saved:
            await self._async_release("Home Assistant wird beendet")

    async def async_unload(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()
        if self._stop_unsub:
            self._stop_unsub()
            self._stop_unsub = None
        if self._applied or self._saved:
            await self._async_release("Integration wird entladen")

    async def _async_save(self) -> None:
        await self._store.async_save({"settings": self.settings, "saved": self._saved})

    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    # ---------------------------------------------------------- Einstellungen
    @property
    def write_allowed(self) -> bool:
        return bool(getattr(self.hub, "write_enabled", False))

    @property
    def pv_entity(self) -> Optional[str]:
        return self.entry.data.get(CONF_PV_FORECAST_ENTITY) or None

    async def async_set(self, key: str, value: Any) -> None:
        if key not in self.settings:
            raise ValueError(key)
        if key == "mode" and value not in ("off", "limit", "auto"):
            raise ValueError(value)
        if key in SETTINGS_LIMITS:
            lo, hi = SETTINGS_LIMITS[key]
            value = max(lo, min(hi, float(value)))
        if key == "active":
            value = bool(value)
            if value and not self.write_allowed:
                raise PermissionError("Schreiben ist in den Optionen der Integration deaktiviert.")
            self._control_error = None
            self._pause_until = None
        self.settings[key] = value
        await self._async_save()
        if key == "price_offset":
            self._rebuild_slots()
        await self._async_tick()

    # ---------------------------------------------------------- Preise
    async def _async_refresh_prices(self, now: datetime) -> None:
        if self._prices_at and now - self._prices_at < PRICE_REFRESH:
            return
        # bei Fehlern nach einer Minute erneut versuchen
        self._prices_at = now - PRICE_REFRESH + PRICE_RETRY
        if not self.hass.services.has_service("tibber", "get_prices"):
            self._price_error = "Tibber-Integration nicht gefunden (Aktion tibber.get_prices fehlt)."
            self._entries = []
            self._rebuild_slots()
            return
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        try:
            resp = await self.hass.services.async_call(
                "tibber", "get_prices",
                {"start": start.strftime("%Y-%m-%d %H:%M:%S"),
                 "end": (start + timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")},
                blocking=True, return_response=True,
            )
        except Exception as err:  # Preisquelle darf die Integration nicht stören
            self._price_error = f"Tibber-Preise nicht abrufbar: {err}"
            _LOGGER.debug("tibber.get_prices failed", exc_info=True)
            return
        homes = (resp or {}).get("prices") or {}
        wanted = (self.entry.data.get(CONF_TIBBER_HOME) or "").strip()
        key = wanted if wanted in homes else next(iter(homes), None)
        if key is None:
            self._price_error = "Tibber liefert keine Preise."
            return
        if wanted and wanted not in homes:
            self._price_error = f"Tibber-Zuhause „{wanted}“ nicht gefunden, nutze „{key}“."
        else:
            self._price_error = None
        self._entries = list(homes[key])
        self.price_home = key
        self._prices_at = now
        self._rebuild_slots()

    def _rebuild_slots(self) -> None:
        def _parse(text: str) -> datetime:
            d = dt_util.parse_datetime(text)
            if d is None:
                raise ValueError(text)
            return d if d.tzinfo else d.replace(tzinfo=dt_util.get_default_time_zone())

        self.slots = slots_from_entries(self._entries, float(self.settings["price_offset"]), parse=_parse)

    # ---------------------------------------------------------- Messwerte
    def _soc(self) -> Optional[float]:
        d = self.hub.data or {}
        for k in ("battery_1_soc", "bms_bat1_soc", "batterylevel"):
            v = _num(d.get(k))
            if v is not None:
                return v
        return None

    def capacity_kwh(self) -> Optional[float]:
        d = self.hub.data or {}
        v, ah = _num(d.get("battery_1_voltage")), _num(d.get("battery_capacity_ah"))
        if v and ah:
            return round(v * ah / 1000.0, 1)
        return _num(self.entry.data.get(CONF_BATTERY_NOMINAL_CAPACITY_KWH, DEFAULT_BATTERY_NOMINAL_CAPACITY_KWH))

    def rated_w(self) -> float:
        rated = _num((self.hub.data or {}).get("power_rated"))
        if rated and rated > 500:
            return rated
        kw = _num(self.entry.data.get(CONF_INVERTER_NOMINAL_POWER_KW, DEFAULT_INVERTER_NOMINAL_POWER_KW)) or 6.0
        return kw * 1000.0

    def pv_forecast(self) -> Optional[float]:
        """PV-Energie der nächsten 24 h: bevorzugt aus dem äußeren Regelkreis, sonst Sensor aus den Optionen."""
        if self.forecast is not None:
            kwh = self.forecast.pv_energy_kwh(24.0)
            if kwh is not None:
                return kwh
        if not self.pv_entity:
            return None
        st = self.hass.states.get(self.pv_entity)
        if st is None:
            return None
        v = _num(st.state)
        if v is None:
            return None
        unit = (st.attributes.get("unit_of_measurement") or "").lower()
        return v / 1000.0 if unit == "wh" else v

    def clock_offset(self) -> Optional[timedelta]:
        """Abweichung der Wechselrichter-Uhr; Bezug ist der Zeitpunkt, an dem der Wert neu gelesen wurde."""
        raw = (self.hub.data or {}).get("inverter_time")
        if not raw:
            return None
        if raw != self._clock_raw:
            self._clock_raw, self._clock_seen = raw, dt_util.now().replace(tzinfo=None)
        try:
            inv = datetime.fromisoformat(str(raw))
        except ValueError:
            return None
        return inv.replace(tzinfo=None) - self._clock_seen

    # ---------------------------------------------------------- Takt
    async def _async_tick(self, *_: Any) -> None:
        if self._busy:
            self._pending = True
            return
        self._busy = True
        self._pending = False
        self._stop_unsub: Optional[CALLBACK_TYPE] = None
        try:
            now = dt_util.now()
            await self._async_refresh_prices(now)
            s = self.settings
            self.result = plan(PlanInput(
                now=now, slots=self.slots, mode=s["mode"], soc=self._soc(),
                capacity_kwh=self.capacity_kwh(), target_soc=float(s["target_soc"]),
                charge_kw=float(s["charge_kw"]), price_limit=float(s["price_limit"]),
                min_spread=float(s["min_spread"]), efficiency=float(s["efficiency"]) / 100.0,
                pv_forecast_kwh=self.pv_forecast(), pv_credit=float(s["pv_credit"]),
            ))
            await self._async_apply(now)
        finally:
            self._busy = False
            self._notify()
        if self._pending:
            self.hass.async_create_task(self._async_tick())

    def _keep_applied(self, now: datetime) -> bool:
        """Laufendes Fenster bis zu seinem Ende halten (keine Schreibstürme an Intervallgrenzen)."""
        return bool(self._applied and self._applied_until and now < self._applied_until
                    and self.result.status not in ("off", "full", "no_data"))

    async def _async_apply(self, now: datetime) -> None:
        enabled = self.settings["active"] and self.settings["mode"] != "off"
        want = None
        if enabled and self.result.current_block:
            start, end = write_window(self.result.current_block, now)
            pct = int(round(min(100.0, max(1.0, float(self.settings["charge_kw"]) * 1000.0
                                           / self.rated_w() * 100.0))))
            want = (start, end, pct)
            if start == end:      # z. B. Zeitumstellung: kein gültiges Fenster
                want = None

        if self._applied and enabled:
            if self._detect_override():
                return
            if want is None and self._keep_applied(now):
                return

        if want is None:
            if (self._applied or self._saved) and not (self._pause_until and now < self._pause_until):
                await self._async_release("kein Ladeblock aktiv")
            return
        if not self.write_allowed:
            self._control_error = "Schreiben ist in den Optionen deaktiviert."
            return
        if self._pause_until and now < self._pause_until:
            return
        if want == self._applied:
            return
        cap = self.capacity_kwh() or 0
        if not self._applied and cap and self.result.need_kwh < cap * REENGAGE_SOC / 100.0:
            return               # Hysterese: erst bei nennenswertem Bedarf neu starten
        off = self.clock_offset()
        if off is not None and abs(off) > CLOCK_TOLERANCE:
            self._control_error = (f"Uhr des Wechselrichters weicht {off.total_seconds() / 60:.0f} min ab – "
                                   "bitte „Uhrzeit synchronisieren“ drücken. Kein Ladefenster gesetzt.")
            return
        await self._async_engage(*want, now=now)

    def _detect_override(self) -> bool:
        """Hat ein anderes System (z. B. EKD-HEMS) unsere Werte überschrieben?"""
        d = self.hub.data or {}
        changed = [k for k, v in self._written.items() if k in d and d[k] is not None and int(d[k]) != v]
        if not changed:
            return False
        self._control_error = ("Ein anderes System hat die Einstellungen überschrieben ("
                               + ", ".join(changed) + "). Steuerung wurde ausgeschaltet – bitte das "
                               "preisbasierte Laden in der Ampere.IQ-App deaktivieren.")
        _LOGGER.warning("Netzladen: %s", self._control_error)
        self.settings["active"] = False
        self.hass.async_create_task(self._async_save())
        self._applied = None
        self._applied_until = None
        return True

    async def _write(self, key: str, value: Any) -> None:
        await self.hub.async_write_value(key, value)

    async def _async_engage(self, start: str, end: str, pct: int, now: datetime) -> None:
        try:
            fresh = await self.hub.async_read_values(FRESH_KEYS)
            app_mode = int(fresh["app_mode"])
            outside = int(fresh["tou_outside_mode"])
            mask = int(fresh["charge_slot_enable"])
            if self._saved is None:
                if app_mode not in RESTORABLE_MODES:
                    raise RuntimeError(f"Betriebsart {app_mode} kann nicht wiederhergestellt werden – "
                                       "bitte am Wechselrichter eine Betriebsart 0–3 wählen")
                self._saved = {"app_mode": app_mode, "tou_outside_mode": outside}
                await self._async_save()
            await self._write(f"charge{SLOT}_start", start)
            await self._write(f"charge{SLOT}_end", end)
            await self._write(f"charge{SLOT}_days", 1 << now.weekday())   # nur heute
            await self._write(f"charge{SLOT}_power", pct)
            if outside != 1:
                await self._write("tou_outside_mode", 1)
            if not mask & SLOT_BIT:
                await self._write("charge_slot_enable", mask | SLOT_BIT)
            if app_mode != 1:
                await self._write("app_mode", 1)
            self._written = {"app_mode": 1, "tou_outside_mode": 1,
                             "charge_slot_enable": mask | SLOT_BIT}
            self._applied = (start, end, pct)
            hh, mm = (int(x) for x in end.split(":"))
            until = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            self._applied_until = until if until > now else until + timedelta(days=1)
            self._control_error = None
            limit = (self.hub.data or {}).get("grid_max_charge_power")
            if isinstance(limit, (int, float)) and limit < pct:
                self._control_error = (f"Hinweis: max. Netzbezug 0x364F steht auf {limit:.0f} % und begrenzt "
                                       f"die Ladeleistung ({pct} % angefordert).")
            _LOGGER.info("Netzladen: Ladefenster %s–%s mit %s %% gesetzt", start, end, pct)
        except Exception as err:
            self._control_error = f"Ladefenster konnte nicht gesetzt werden: {err}"
            self._pause_until = now + ERROR_PAUSE
            _LOGGER.warning("Netzladen: %s", err)
            if self._saved or self._applied:
                await self._async_release("Fehler beim Setzen")

    async def _async_release(self, reason: str) -> None:
        if not self.write_allowed:
            return
        try:
            fresh = await self.hub.async_read_values(FRESH_KEYS)
            mask = int(fresh["charge_slot_enable"])
            if mask & SLOT_BIT:
                await self._write("charge_slot_enable", mask & ~SLOT_BIT)
            if self._saved:
                # nur zurücksetzen, was noch unserem Wert entspricht (sonst hat ein anderes System übernommen)
                if int(fresh["app_mode"]) == 1 and self._saved["app_mode"] != 1:
                    await self._write("app_mode", self._saved["app_mode"])
                if int(fresh["tou_outside_mode"]) == 1 and self._saved["tou_outside_mode"] != 1:
                    await self._write("tou_outside_mode", self._saved["tou_outside_mode"])
            self._saved = None
            self._applied = None
            self._applied_until = None
            self._written = {}
            await self._async_save()
            _LOGGER.info("Netzladen: Ladefenster zurückgenommen (%s)", reason)
        except Exception as err:
            self._control_error = f"Zurücksetzen fehlgeschlagen ({reason}): {err}"
            self._pause_until = dt_util.now() + ERROR_PAUSE
            _LOGGER.warning("Netzladen: %s", self._control_error)

    # ---------------------------------------------------------- Anzeige
    def attributes(self) -> dict[str, Any]:
        r = self.result
        now = dt_util.now()
        horizon = now - timedelta(hours=1)
        sel = {s.start for s in r.selected}
        prices = [[s.start.isoformat(), round(s.price, 2), 1 if s.start in sel else 0]
                  for s in self.slots if s.end > horizon]
        step = int((self.slots[0].end - self.slots[0].start).total_seconds() // 60) if self.slots else None
        blk = lambda b: [b[0].isoformat(), b[1].isoformat()] if b else None  # noqa: E731
        return {
            "ampere_grid_charge": True,
            "mode": self.settings["mode"],
            "active": self.settings["active"],
            "write_allowed": self.write_allowed,
            "message": self._control_error or self._price_error or r.message,
            "plan_message": r.message,
            "error": self._control_error or self._price_error,
            "current_price": r.current_price,
            "avg_price": r.avg_price,
            "reference_price": r.reference_price,
            "threshold": r.threshold,
            "need_kwh": r.need_kwh,
            "grid_kwh": r.grid_kwh,
            "est_cost_eur": r.est_cost_eur,
            "target_soc": self.settings["target_soc"],
            "target_eff": r.target_eff,
            "soc": self._soc(),
            "capacity_kwh": self.capacity_kwh(),
            "charge_kw": self.settings["charge_kw"],
            "price_limit": self.settings["price_limit"],
            "min_spread": self.settings["min_spread"],
            "pv_entity": self.pv_entity or ("forecast" if self.forecast and self.forecast.get("pv_kw") else None),
            "pv_forecast_kwh": self.pv_forecast(),
            "current_block": blk(r.current_block),
            "next_block": blk(r.next_block),
            "applied_window": list(self._applied) if self._applied else None,
            "interval_minutes": step,
            "price_source": "Tibber",
            "prices": prices,
        }
