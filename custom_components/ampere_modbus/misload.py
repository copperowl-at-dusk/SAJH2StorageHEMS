"""Mis-charging: grid charging at night that PV would have done the next day.

Per day D three energies are measured from the inverter flows:

* ``grid_kwh`` – energy that went from the grid into the battery (min of battery charge
  power and grid import) between 12:00 of the day before and 12:00 of day D (the night before D);
* ``spill_kwh`` – energy fed into the grid on day D while the battery was full (state of charge
  ≥ FULL_SOC): PV that could not be stored;
* ``empty_kwh`` – energy taken from the grid on day D while the battery was at its floor
  (shortfall: the battery was too empty).

The mis-charge of day D is ``min(grid_kwh, spill_kwh)``: grid energy that pushed PV out of the battery.

From the finished days the *caution* of predictive grid charging is adjusted slowly, within fixed
limits: many mis-charged days lower it (smaller consumption margin, PV forecast closer to the
median), a shortfall raises it again. The caution is 1.0 (as set) … CAUTION_MIN.

Pure logic, no Home Assistant; the grid charging controller feeds it with samples.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Optional

FULL_SOC = 98.0          # % – battery counts as full
EMPTY_MARGIN = 1.5       # % above the discharge floor counts as empty
MAX_GAP_S = 300.0        # longer gaps between samples are not integrated
KEEP_DAYS = 60
CAUTION_MIN, CAUTION_MAX, CAUTION_STEP = 0.4, 1.0, 0.1
MIS_DAY_KWH = 0.5        # a day counts as mis-charged from this much
EMPTY_DAY_KWH = 1.0      # a day counts as short from this much
QUIET_KWH = 0.3          # "hardly any": below this


@dataclass
class Day:
    """Measured energies of one day (kWh)."""

    grid_kwh: float = 0.0
    spill_kwh: float = 0.0
    empty_kwh: float = 0.0

    @property
    def mis_kwh(self) -> float:
        """Grid energy that pushed PV out of the battery."""
        return min(self.grid_kwh, self.spill_kwh)

    def as_list(self) -> list[float]:
        return [round(self.grid_kwh, 2), round(self.spill_kwh, 2), round(self.empty_kwh, 2)]


@dataclass
class Tracker:
    """Integrates the flows per day and adjusts the caution after each finished day."""

    days: dict[date, Day] = field(default_factory=dict)
    caution: float = CAUTION_MAX
    judged: Optional[date] = None          # last day whose result changed the caution
    _last: Optional[datetime] = None

    # ---------------------------------------------------------------- samples
    def sample(self, now: datetime, battery_w: Optional[float], grid_w: Optional[float],
               soc: Optional[float], floor_soc: Optional[float]) -> None:
        """Add one sample (signed flows: battery + charging, grid + import; local time)."""
        last, self._last = self._last, now
        if last is None or battery_w is None or grid_w is None:
            return
        dt = (now - last).total_seconds()
        if not 0 < dt <= MAX_GAP_S:
            return
        h = dt / 3600.0
        if battery_w > 0 and grid_w > 0:
            # The night before D: 12:00 of D-1 … 12:00 of D.
            night_of = (now + timedelta(hours=12)).date()
            self._day(night_of).grid_kwh += min(battery_w, grid_w) / 1000.0 * h
        if soc is not None and soc >= FULL_SOC and grid_w < 0:
            self._day(now.date()).spill_kwh += -grid_w / 1000.0 * h
        if soc is not None and grid_w > 0 and battery_w <= 50 and soc <= (floor_soc or 10.0) + EMPTY_MARGIN:
            self._day(now.date()).empty_kwh += grid_w / 1000.0 * h

    def _day(self, d: date) -> Day:
        if d not in self.days:
            self.days[d] = Day()
        return self.days[d]

    # ---------------------------------------------------------------- caution
    def judge(self, today: date) -> Optional[dict[str, Any]]:
        """Adjust the caution once per finished day (yesterday); returns the change or None.

        A finished day is the day before ``today``. Mis-charged (≥ MIS_DAY_KWH) without shortfall:
        one step less cautious. Short (≥ EMPTY_DAY_KWH) without mis-charge: one step more cautious.
        """
        day = today - timedelta(days=1)
        if self.judged is not None and day <= self.judged:
            return None
        self.judged = day
        d = self.days.get(day)
        self.prune(today)
        if d is None:
            return None
        before = self.caution
        if d.mis_kwh >= MIS_DAY_KWH and d.empty_kwh < QUIET_KWH:
            self.caution = max(CAUTION_MIN, round(self.caution - CAUTION_STEP, 2))
            why = "mis"
        elif d.empty_kwh >= EMPTY_DAY_KWH and d.mis_kwh < QUIET_KWH:
            self.caution = min(CAUTION_MAX, round(self.caution + CAUTION_STEP, 2))
            why = "short"
        else:
            return None
        if self.caution == before:
            return None
        return {"day": day.isoformat(), "why": why, "frm": before, "to": self.caution,
                "mis_kwh": round(d.mis_kwh, 2), "empty_kwh": round(d.empty_kwh, 2),
                "grid_kwh": round(d.grid_kwh, 2), "spill_kwh": round(d.spill_kwh, 2)}

    def prune(self, today: date) -> None:
        limit = today - timedelta(days=KEEP_DAYS)
        self.days = {d: v for d, v in self.days.items() if d >= limit}

    # ---------------------------------------------------------------- view
    def summary(self, today: date, n: int = 14) -> dict[str, Any]:
        """Finished days (newest first) and totals of the last ``n`` finished days."""
        rows = []
        for i in range(1, n + 1):
            d = today - timedelta(days=i)
            v = self.days.get(d)
            if v is not None:
                rows.append([d.isoformat(), *v.as_list(), round(v.mis_kwh, 2)])
        return {"days": rows, "mis_kwh": round(sum(r[4] for r in rows), 2),
                "mis_days": sum(1 for r in rows if r[4] >= MIS_DAY_KWH),
                "short_days": sum(1 for r in rows if r[3] >= EMPTY_DAY_KWH),
                "caution": self.caution}

    # ---------------------------------------------------------------- store
    def to_store(self) -> dict[str, Any]:
        return {"days": {d.isoformat(): v.as_list() for d, v in self.days.items()},
                "caution": self.caution, "judged": self.judged.isoformat() if self.judged else None}

    @classmethod
    def from_store(cls, data: Any) -> "Tracker":
        t = cls()
        try:
            for k, v in (data or {}).get("days", {}).items():
                t.days[date.fromisoformat(k)] = Day(float(v[0]), float(v[1]), float(v[2]))
            c = float((data or {}).get("caution", CAUTION_MAX))
            t.caution = min(CAUTION_MAX, max(CAUTION_MIN, c))
            j = (data or {}).get("judged")
            t.judged = date.fromisoformat(j) if j else None
        except (TypeError, ValueError, AttributeError, IndexError):
            return cls()
        return t


def blend_pv(p25: Optional[float], p50: Optional[float], caution: float) -> Optional[float]:
    """PV forecast for the plan: P25 at full caution, towards P50 as the caution drops."""
    if p25 is None:
        return p50
    if p50 is None:
        return p25
    share = (CAUTION_MAX - caution) / (CAUTION_MAX - CAUTION_MIN)      # 0 … 1
    return p25 + max(0.0, min(1.0, share)) * (p50 - p25)
