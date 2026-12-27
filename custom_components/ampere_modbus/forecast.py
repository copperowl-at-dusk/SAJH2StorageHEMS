"""Eingang für den äußeren Regelkreis: PV-Prognose und Dunkelflaute-Wahrscheinlichkeit.

Der äußere Regelkreis (eigenes Prognosemodell) liefert zwei Zeitreihen über die
kommenden zwei Tage in 15-Minuten-Auflösung über die Aktion
``ampere_modbus.set_forecast``:

    start:         Beginn des ersten Intervalls (ISO 8601 mit Zeitzone)
    step_minutes:  Intervalllänge, Standard 15
    pv_kw:         mittlere PV-Leistung je Intervall in kW (≥ 0)
    dunkelflaute:  Wahrscheinlichkeit je Intervall, 0 … 1
    source:        Name des Modells (optional)

Beide Reihen sind unabhängig: Eine Aktion mit nur ``pv_kw`` lässt die
Dunkelflaute-Reihe unverändert und umgekehrt. Die Daten liegen im Speicher der
Integration (übersteht Neustarts). Nach ``MAX_AGE`` gelten sie als veraltet.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

MAX_VALUES = 2 * 24 * 4 + 8        # zwei Tage à 15 min plus Reserve
MAX_AGE = timedelta(hours=36)
MAX_PV_KW = 1000.0
SERIES = {"pv_kw": (0.0, MAX_PV_KW), "dunkelflaute": (0.0, 1.0)}


class ForecastError(ValueError):
    """Ungültige Prognosedaten."""


@dataclass
class Series:
    start: datetime
    step: timedelta
    values: list[float]
    received: datetime
    source: Optional[str] = None

    @property
    def end(self) -> datetime:
        return self.start + len(self.values) * self.step

    def fresh(self, now: datetime) -> bool:
        return now - self.received <= MAX_AGE and self.end > now

    def at(self, t: datetime) -> Optional[float]:
        i = int((t - self.start) // self.step)
        return self.values[i] if 0 <= i < len(self.values) else None

    def integral_h(self, a: datetime, b: datetime) -> float:
        """Summe Wert × Stunden zwischen a und b (anteilige Intervalle)."""
        total = 0.0
        for i, v in enumerate(self.values):
            s = self.start + i * self.step
            overlap = (min(s + self.step, b) - max(s, a)).total_seconds()
            if overlap > 0:
                total += v * overlap / 3600.0
        return total

    def max_between(self, a: datetime, b: datetime) -> Optional[float]:
        vals = [v for i, v in enumerate(self.values)
                if self.start + (i + 1) * self.step > a and self.start + i * self.step < b]
        return max(vals) if vals else None

    def points(self, now: datetime) -> list[list[Any]]:
        """[[start, Wert], …] ab dem laufenden Intervall."""
        return [[(self.start + i * self.step).isoformat(), v] for i, v in enumerate(self.values)
                if self.start + (i + 1) * self.step > now]

    def to_store(self) -> dict[str, Any]:
        return {"start": self.start.isoformat(), "step_minutes": int(self.step.total_seconds() // 60),
                "values": self.values, "received": self.received.isoformat(), "source": self.source}

    @classmethod
    def from_store(cls, d: Optional[dict[str, Any]],
                   parse: Callable[[str], Optional[datetime]] = datetime.fromisoformat) -> Optional["Series"]:
        try:
            return cls(parse(d["start"]), timedelta(minutes=int(d["step_minutes"])),
                       [float(x) for x in d["values"]], parse(d["received"]), d.get("source"))
        except (KeyError, TypeError, ValueError):
            return None


def parse_forecast(data: dict[str, Any], now: datetime,
                   parse: Callable[[str], Optional[datetime]] = datetime.fromisoformat) -> dict[str, Series]:
    """Daten der Aktion prüfen; liefert die übergebenen Reihen nach Name."""
    raw_start = data.get("start")
    try:
        start = parse(str(raw_start)) if raw_start else None
    except ValueError:
        start = None
    if start is None:
        raise ForecastError("start fehlt oder ist kein Zeitpunkt")
    if start.tzinfo is None:
        raise ForecastError("start braucht eine Zeitzone, z. B. 2026-12-28T00:00:00+01:00")
    if start > now + timedelta(days=2):
        raise ForecastError("start liegt mehr als zwei Tage in der Zukunft")
    step_min = int(data.get("step_minutes") or 15)
    if step_min not in (5, 10, 15, 30, 60):
        raise ForecastError("step_minutes muss 5, 10, 15, 30 oder 60 sein")
    source = str(data["source"])[:80] if data.get("source") else None

    out: dict[str, Series] = {}
    for key, (lo, hi) in SERIES.items():
        vals = data.get(key)
        if vals is None:
            continue
        if not isinstance(vals, (list, tuple)) or not vals:
            raise ForecastError(f"{key} muss eine nicht leere Liste sein")
        if len(vals) > MAX_VALUES:
            raise ForecastError(f"{key}: höchstens {MAX_VALUES} Werte")
        clean = []
        for i, v in enumerate(vals):
            try:
                f = float(v)
            except (TypeError, ValueError) as err:
                raise ForecastError(f"{key}[{i}] ist keine Zahl") from err
            if f != f or not lo <= f <= hi:
                raise ForecastError(f"{key}[{i}] = {v} liegt außerhalb {lo:g} … {hi:g}")
            clean.append(round(f, 4))
        out[key] = Series(start, timedelta(minutes=step_min), clean, now, source)
    if not out:
        raise ForecastError("pv_kw oder dunkelflaute angeben")
    return out
