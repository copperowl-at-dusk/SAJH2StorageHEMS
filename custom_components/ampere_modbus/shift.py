"""Solar-Ladeverschiebung (Teil 2b, reine Logik).

Ziel: An Tagen mit reichlich Solarüberschuss lädt der Speicher morgens nur
gebremst und nimmt die Mittagsspitze auf; so sinkt die Einspeisespitze ins
Netz, und der Speicher wird trotzdem voll. Keine Stundenprognose – die
Entscheidung beruht auf den gelernten Tagesbilanzen, der Rest wird über
Schutzregeln im Minutentakt abgesichert.

Entscheidung (einmal am Tag, sobald PV erzeugt):
- Tagestyp der letzten Tage = „Überschuss“ und
- mittlerer Solarüberschuss ≥ 1,5 × freier Platz im Speicher.

Freigabe der vollen Ladeleistung (die erste Bedingung, die eintritt):
- geplante Freigabezeit: Mitte des gelernten PV-Fensters − 90 min + Lernversatz,
  begrenzt auf PV-Beginn + 1 h … min(späteste Freigabe, PV-Ende − 3 h)
- Einspeisung erreicht die Einspeisegrenze (Standard 60 % der PV-Nennleistung)
- Ladestand fällt zurück: freier Platz > Restzeit bis PV-Ende − 1 h × halbe
  maximale Ladeleistung
- Netzladung läuft
Einmal freigegeben, bleibt es für den Tag dabei (wenige Schreibvorgänge).

Lernversatz (täglich): War der Speicher an einem Verschiebetag mehr als 3 h
vor PV-Ende voll, wird 30 min später freigegeben; wurde er nicht voll, 60 min
früher. Grenzen ±180 min.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Any, Optional

SURPLUS_FACTOR = 1.5
OFFSET_LATER = 30
OFFSET_EARLIER = 60
OFFSET_LIMIT = 180
EXPORT_MARGIN_W = 300


def _de(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def _at(day: datetime, t: time) -> datetime:
    return day.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)


def _parse_hm(text: Optional[str]) -> Optional[time]:
    if not text:
        return None
    h, m = text.split(":")[:2]
    return time(int(h), int(m))


def mean_time(values: list[Optional[str]]) -> Optional[time]:
    mins = [int(v[:2]) * 60 + int(v[3:5]) for v in values if v]
    if not mins:
        return None
    m = round(sum(mins) / len(mins))
    return time(m // 60, m % 60)


@dataclass
class DayState:
    day: str
    decided: bool = False
    shift: bool = False
    reason: str = ""
    release_at: Optional[str] = None      # geplante Freigabe (ISO)
    released_at: Optional[str] = None     # tatsächliche Freigabe (ISO)
    release_reason: Optional[str] = None
    offset_min: int = 0
    braked: bool = False                  # Bremse wurde tatsächlich geschrieben
    skip: bool = False                    # Grenze stand schon niedriger – nicht bremsen

    def as_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


@dataclass
class ShiftInput:
    now: datetime
    mode: str                              # off | auto
    balance: dict[str, Any]                # summary() der Tagesbilanz
    pv_start: Optional[time]
    pv_end: Optional[time]
    soc: Optional[float]
    capacity_kwh: Optional[float]
    max_charge_kw: float
    pv_w: float = 0.0
    export_w: float = 0.0
    export_limit_w: float = 0.0
    latest_release: float = 14.0           # Uhrzeit als Stunden, z. B. 14.0
    offset_min: int = 0
    grid_charging: bool = False


@dataclass
class ShiftResult:
    status: str        # off | no_data | waiting_pv | not_today | braking | released | done
    message: str
    want_brake: bool = False
    release_at: Optional[datetime] = None
    window: Optional[tuple[datetime, datetime]] = None
    state: Optional[DayState] = None
    checks: dict[str, Any] = field(default_factory=dict)


def adapt_offset(offset: int, shifted_yesterday: bool, full_time: Optional[str],
                 pv_end: Optional[str]) -> tuple[int, str]:
    """Lernversatz aus dem Ergebnis des letzten Verschiebetags."""
    if not shifted_yesterday:
        return offset, "kein Verschiebetag"
    end = _parse_hm(pv_end)
    full = _parse_hm(full_time)
    if full is None:
        return max(-OFFSET_LIMIT, offset - OFFSET_EARLIER), "nicht voll geworden → früher freigeben"
    if end and (end.hour * 60 + end.minute) - (full.hour * 60 + full.minute) > 180:
        return min(OFFSET_LIMIT, offset + OFFSET_LATER), "zu früh voll → später freigeben"
    return offset, "passend"


def step(inp: ShiftInput, state: Optional[DayState]) -> ShiftResult:
    now = inp.now
    today = now.date().isoformat()
    if state is None or state.day != today:
        state = DayState(day=today, offset_min=inp.offset_min)
    if inp.mode != "auto":
        return ShiftResult("off", "Solarverschiebung ist aus.", state=state)
    if not inp.pv_start or not inp.pv_end or inp.soc is None or not inp.capacity_kwh:
        return ShiftResult("no_data", "Noch keine Lerndaten oder kein Ladezustand – keine Verschiebung.", state=state)

    start, end = _at(now, inp.pv_start), _at(now, inp.pv_end)
    window = (start, end)
    if now >= end:
        msg = state.reason or "PV-Erzeugung für heute beendet."
        return ShiftResult("done", msg, window=window, state=state)

    room = max(0.0, (100.0 - inp.soc) / 100.0 * inp.capacity_kwh)
    if not state.decided:
        if now < start and inp.pv_w < 100:
            return ShiftResult("waiting_pv", f"Entscheidung, sobald die PV erzeugt (ab etwa {inp.pv_start:%H:%M} Uhr).",
                               window=window, state=state)
        surplus = inp.balance.get("surplus_kwh") or 0.0
        typ = inp.balance.get("type")
        state.decided = True
        if typ != "surplus":
            names = {"tight": "knapp", "deficit": "Defizit", "dark": "Dunkelflaute", "learning": "noch lernend"}
            state.reason = f"Heute keine Verschiebung: Tagestyp {names.get(typ, typ or 'unbekannt')}."
        elif surplus < SURPLUS_FACTOR * room:
            state.reason = (f"Heute keine Verschiebung: Überschuss Ø {_de(surplus)} kWh reicht nicht für "
                            f"1,5 × freien Speicher ({_de(room)} kWh).")
        else:
            mid = start + (end - start) / 2
            planned = mid - timedelta(minutes=90) + timedelta(minutes=state.offset_min)
            latest = now.replace(hour=int(inp.latest_release), minute=int(round((inp.latest_release % 1) * 60)),
                                 second=0, microsecond=0)
            lo, hi = start + timedelta(hours=1), min(latest, end - timedelta(hours=3))
            planned = max(lo, min(hi, planned)) if hi > lo else lo
            state.shift = True
            state.release_at = planned.isoformat()
            state.reason = f"Verschiebung aktiv: volle Ladeleistung ab {planned:%H:%M} Uhr."
        if not state.shift:
            return ShiftResult("not_today", state.reason, window=window, state=state)

    if not state.shift:
        return ShiftResult("not_today", state.reason, window=window, state=state)
    release_at = datetime.fromisoformat(state.release_at)
    if state.released_at:
        return ShiftResult("released", f"Freigegeben um {datetime.fromisoformat(state.released_at):%H:%M} Uhr "
                           f"({state.release_reason}).", release_at=release_at, window=window, state=state)

    safe_end = end - timedelta(hours=1)
    hours_left = max(0.0, (safe_end - now).total_seconds() / 3600)
    capacity_left = hours_left * inp.max_charge_kw * 0.5
    checks = {"room_kwh": round(room, 2), "capacity_left_kwh": round(capacity_left, 2),
              "export_w": round(inp.export_w), "export_limit_w": round(inp.export_limit_w)}
    reason = None
    if now >= release_at:
        reason = "Freigabezeit erreicht"
    elif inp.export_limit_w and inp.export_w >= inp.export_limit_w - EXPORT_MARGIN_W:
        reason = "Einspeisung an der Einspeisegrenze"
    elif room > capacity_left:
        reason = "Ladestand fällt hinter das Tagesziel zurück"
    elif inp.grid_charging:
        reason = "Netzladung läuft"
    if reason:
        state.released_at = now.isoformat()
        state.release_reason = reason
        return ShiftResult("released", f"Freigegeben um {now:%H:%M} Uhr ({reason}).", release_at=release_at,
                           window=window, state=state, checks=checks)
    return ShiftResult("braking", f"Morgens gebremst, volle Ladeleistung ab {release_at:%H:%M} Uhr.",
                       want_brake=True, release_at=release_at, window=window, state=state, checks=checks)
