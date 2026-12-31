"""Backup reserve: current value and preview for dark doldrums (pure logic).

Backup reserve = energy that is not discharged in on-grid operation and is
available during a grid outage:
    (on-grid discharge limit 0x3644 − off-grid limit 0x3645) × capacity

Preview (display only, nothing is written yet): if the dark-doldrums
probability of an interval is above the threshold, the reserve needed to supply
the house for 12 hours is shown; otherwise today's value stays.

12-hour need (fallback until the daily balance model has data):
    mean of the last up to 7 daily loads × 12/24 × safety factor 1.2
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

# Hours the house should be supplied from the battery.
HOURS = 12.0
# Safety factor on the expected need.
SAFETY = 1.2
# Number of daily loads kept.
DAYS = 14


def backup_kwh(ongrid_soc: Optional[float], offgrid_soc: Optional[float], capacity: Optional[float]) -> Optional[float]:
    """Energy between the on-grid and the off-grid discharge limit in kWh.

    Args:
        ongrid_soc: on-grid discharge limit in % (0x3644).
        offgrid_soc: off-grid discharge limit in % (0x3645); missing counts as 0.
        capacity: battery capacity in kWh.

    Returns:
        The reserve in kWh, or None if a required value is missing.
    """
    if ongrid_soc is None or not capacity:
        return None
    floor = max(0.0, float(offgrid_soc or 0.0))
    return round(max(0.0, float(ongrid_soc) - floor) / 100.0 * capacity, 2)


def need_kwh(daily_loads: list[float], fallback_daily: Optional[float]) -> Optional[float]:
    """Energy for 12 hours from the mean daily load (with safety factor).

    ``fallback_daily`` is used while no daily loads have been learned.
    """
    # Only real days count (a 0 means the counter did not run).
    vals = [v for v in daily_loads[-7:] if v and v > 0]
    daily = sum(vals) / len(vals) if vals else fallback_daily
    if not daily:
        return None
    return round(daily * HOURS / 24.0 * SAFETY, 2)


MIN_SOC_FLOOR = 10.0   # % lowest state of charge the integration ever sets as a discharge limit


def reserve_soc_for(need: float, capacity: float, offgrid_soc: Optional[float], upper_soc: Optional[float],
                    floor: float = MIN_SOC_FLOOR) -> float:
    """On-grid discharge limit in % that covers ``need``.

    The result stays at least ``floor`` (the minimum state of charge on the grid, at least 10 %)
    and at most charge upper limit − 5 % (the integration's protective rule between the limits).
    """
    soc = max(0.0, float(offgrid_soc or 0.0)) + need / capacity * 100.0
    top = (float(upper_soc) if upper_soc else 100.0) - 5.0
    return round(min(top, max(max(MIN_SOC_FLOOR, float(floor)), soc)), 1)


def forecast_points(df_points: list[list[Any]], threshold: float, normal_kwh: Optional[float],
                    needed_kwh: Optional[float]) -> list[list[Any]]:
    """Reserve preview per interval as [[start, kWh], …].

    Intervals whose dark-doldrums probability reaches ``threshold`` show the
    larger of today's reserve and the needed reserve.
    """
    if normal_kwh is None:
        return []
    out = []
    for t, p in df_points:
        # t = interval start, p = probability (0 … 1).
        v = max(normal_kwh, needed_kwh) if (needed_kwh is not None and p is not None and p >= threshold) else normal_kwh
        out.append([t, round(v, 2)])
    return out


class DailyLoadLearner:
    """Remembers the daily load (counter "total load today") of the last days."""

    def __init__(self, stored: Optional[dict[str, Any]] = None) -> None:
        """Restore from storage (or start empty)."""
        stored = stored or {}
        self.days: list[list[Any]] = [list(x) for x in stored.get("days", [])][-DAYS:]
        self.current_day: Optional[str] = stored.get("current_day")
        self.current_max: float = float(stored.get("current_max") or 0.0)

    def to_store(self) -> dict[str, Any]:
        """Plain dict for storage."""
        return {"days": self.days, "current_day": self.current_day, "current_max": self.current_max}

    def update(self, today: date, load_today_kwh: Optional[float]) -> bool:
        """Feed the current daily counter; returns True if something worth saving changed.

        The counter resets at midnight, so the highest value of a day is its load.
        """
        if load_today_kwh is None:
            return False
        key = today.isoformat()
        changed = False
        # A new day: keep yesterday's maximum (ignore days that hardly ran).
        if self.current_day and self.current_day != key:
            if self.current_max > 0.5:
                self.days.append([self.current_day, round(self.current_max, 2)])
                self.days = self.days[-DAYS:]
            self.current_max = 0.0
            changed = True
        if self.current_day != key:
            self.current_day = key
            changed = True
        # Track today's maximum.
        if load_today_kwh > self.current_max:
            self.current_max = float(load_today_kwh)
            changed = True
        return changed

    @property
    def values(self) -> list[float]:
        """The learned daily loads in kWh."""
        return [float(v) for _, v in self.days]
