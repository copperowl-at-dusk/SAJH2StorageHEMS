"""Backup-Reserve: aktueller Wert und Vorschau bei Dunkelflaute (reine Logik).

Backup-Reserve = Energie, die im Netzparallelbetrieb nicht entladen wird und bei
Netzausfall zur Verfügung steht:
    (Entladegrenze netzparallel 0x3644 − Inselgrenze 0x3645) × Kapazität

Vorschau (nur Anzeige, noch kein Schreiben): Liegt die Dunkelflaute-
Wahrscheinlichkeit eines Intervalls über der Schwelle, wird die Reserve
benötigt, die das Haus 12 Stunden versorgt; sonst bleibt der heutige Wert.

12-h-Bedarf (vorläufig, bis das Lernmodell aus Teil 2 steht):
    Mittel der letzten bis zu 7 Tagesverbräuche × 12/24 × Sicherheitsfaktor 1,2
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

HOURS = 12.0
SAFETY = 1.2
DAYS = 14


def backup_kwh(ongrid_soc: Optional[float], offgrid_soc: Optional[float], capacity: Optional[float]) -> Optional[float]:
    if ongrid_soc is None or not capacity:
        return None
    floor = max(0.0, float(offgrid_soc or 0.0))
    return round(max(0.0, float(ongrid_soc) - floor) / 100.0 * capacity, 2)


def need_kwh(daily_loads: list[float], fallback_daily: Optional[float]) -> Optional[float]:
    vals = [v for v in daily_loads[-7:] if v and v > 0]
    daily = sum(vals) / len(vals) if vals else fallback_daily
    if not daily:
        return None
    return round(daily * HOURS / 24.0 * SAFETY, 2)


def reserve_soc_for(need: float, capacity: float, offgrid_soc: Optional[float], upper_soc: Optional[float]) -> float:
    """Entladegrenze, die den Bedarf deckt; begrenzt durch Ladegrenze − 5 (Regel der Integration)."""
    soc = max(0.0, float(offgrid_soc or 0.0)) + need / capacity * 100.0
    top = (float(upper_soc) if upper_soc else 100.0) - 5.0
    return round(min(top, max(5.0, soc)), 1)


def forecast_points(df_points: list[list[Any]], threshold: float, normal_kwh: Optional[float],
                    needed_kwh: Optional[float]) -> list[list[Any]]:
    """Vorschau der Reserve je Intervall: [[start, kWh], …]."""
    if normal_kwh is None:
        return []
    out = []
    for t, p in df_points:
        v = max(normal_kwh, needed_kwh) if (needed_kwh is not None and p is not None and p >= threshold) else normal_kwh
        out.append([t, round(v, 2)])
    return out


class DailyLoadLearner:
    """Merkt sich den Tagesverbrauch (Zähler „Gesamtverbrauch heute“) der letzten Tage."""

    def __init__(self, stored: Optional[dict[str, Any]] = None) -> None:
        stored = stored or {}
        self.days: list[list[Any]] = [list(x) for x in stored.get("days", [])][-DAYS:]
        self.current_day: Optional[str] = stored.get("current_day")
        self.current_max: float = float(stored.get("current_max") or 0.0)

    def to_store(self) -> dict[str, Any]:
        return {"days": self.days, "current_day": self.current_day, "current_max": self.current_max}

    def update(self, today: date, load_today_kwh: Optional[float]) -> bool:
        """Mit dem aktuellen Tageszähler füttern; True, wenn sich etwas zum Speichern geändert hat."""
        if load_today_kwh is None:
            return False
        key = today.isoformat()
        changed = False
        if self.current_day and self.current_day != key:
            if self.current_max > 0.5:
                self.days.append([self.current_day, round(self.current_max, 2)])
                self.days = self.days[-DAYS:]
            self.current_max = 0.0
            changed = True
        if self.current_day != key:
            self.current_day = key
            changed = True
        if load_today_kwh > self.current_max:
            self.current_max = float(load_today_kwh)
            changed = True
        return changed

    @property
    def values(self) -> list[float]:
        return [float(v) for _, v in self.days]
