"""Shadow balance of the battery: grid and PV energy kept apart (pure logic, R07).

For information only – not for billing.  The MiSpeL rules of the Federal Network
Agency (decision 618-25-02 of 1 Oct 2026) need calibrated meters and apply only
to plants in direct marketing; a home with a fixed feed-in tariff cannot use them.
This balance shows what the battery holds and passes on, from the inverter's own
measurements, so the owner can see the figures and check that the battery never
feeds the grid.

At every inverter poll (about 15 s), the flows that happen *at the same time*
are assigned in a fixed order (same idea as the "Abgrenzungsoption", but finer
than its quarter hours, so moments that only share a quarter are not mixed up):

* grid import goes first to battery charging:   grid→battery = min(import, charge)
* the rest of the charge comes from PV:          PV→battery   = charge − grid→battery
* export is first assigned to battery discharge: battery→grid = min(export, discharge)
* the rest of the discharge supplies the house;
* the rest of the export is PV fed into the grid: PV→grid = export − battery→grid.

Example: a battery charged full from the grid at night, then PV surplus at noon.
The battery neither charges nor discharges while the surplus is exported, so
battery→grid stays 0 – the export is PV only.  The grid energy stays in the
battery until the house uses it.

The battery content is kept as two parts (grid, PV).  Charging adds to its part;
discharging takes from both in proportion (mixed storage).  After each quarter
both parts are scaled to the measured content (state of charge × capacity), so
the losses are shared in proportion as well.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Optional

QUARTER_S = 900
MAX_GAP_S = 180          # longer gaps between polls are not bridged
KEEP_DAYS = 400
PAUSCHAL_KWH_PER_KWP = 500.0   # Pauschaloption: eligible feed-in up to 500 kWh per kWp and year (§ 19 Abs. 3c EEG)

# Fields of a day (kWh).
FIELDS = ("import", "export", "charge", "discharge", "grid_to_bat", "pv_to_bat", "bat_to_grid",
          "bat_to_house_grid", "bat_to_house_pv", "pv_to_grid")


def _quarter(t: datetime) -> datetime:
    return t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)


@dataclass
class Quarter:
    """Energy of the running quarter hour (Wh)."""
    start: datetime
    imp: float = 0.0
    exp: float = 0.0
    chg: float = 0.0
    dis: float = 0.0
    g2b: float = 0.0      # grid import and battery charge at the same time
    b2g: float = 0.0      # battery discharge and export at the same time


@dataclass
class ShadowBalance:
    """Running shadow balance; ``sample`` is called at every inverter poll."""
    pool_grid: float = 0.0                       # kWh of grid origin in the battery
    pool_pv: float = 0.0                         # kWh of PV origin in the battery
    days: dict[str, dict[str, float]] = field(default_factory=dict)
    totals: dict[str, float] = field(default_factory=lambda: {f: 0.0 for f in FIELDS})
    first: Optional[str] = None                  # first day with data
    _q: Optional[Quarter] = None
    _last: Optional[datetime] = None
    _last_flows: Optional[tuple[float, float]] = None

    # ---------------------------------------------------------------- sampling
    def sample(self, now: datetime, battery_w: Optional[float], grid_w: Optional[float],
               soc: Optional[float], capacity_kwh: Optional[float]) -> bool:
        """Integrate one poll (battery + charge / − discharge, grid + import / − export).

        Returns True when a quarter hour was closed (the caller may save).
        """
        closed = False
        last, self._last = self._last, now
        flows, self._last_flows = self._last_flows, (
            (battery_w, grid_w) if battery_w is not None and grid_w is not None else None)
        if self._q is None:
            self._q = Quarter(_quarter(now))
        if last is not None and flows is not None:
            dt = (now - last).total_seconds()
            if 0 < dt <= MAX_GAP_S:
                # Power of the previous poll held until now, split at the quarter boundary.
                t = last
                while t < now:
                    q_end = _quarter(t) + timedelta(seconds=QUARTER_S)
                    seg = (min(now, q_end) - t).total_seconds()
                    if self._q.start != _quarter(t):
                        self._close(soc, capacity_kwh)
                        closed = True
                        self._q = Quarter(_quarter(t))
                    b, g = flows
                    self._q.chg += max(0.0, b) * seg / 3600.0
                    self._q.dis += max(0.0, -b) * seg / 3600.0
                    self._q.imp += max(0.0, g) * seg / 3600.0
                    self._q.exp += max(0.0, -g) * seg / 3600.0
                    self._q.g2b += min(max(0.0, g), max(0.0, b)) * seg / 3600.0
                    self._q.b2g += min(max(0.0, -g), max(0.0, -b)) * seg / 3600.0
                    t = min(now, q_end)
        if self._q.start != _quarter(now):
            self._close(soc, capacity_kwh)
            closed = True
            self._q = Quarter(_quarter(now))
        return closed

    def _close(self, soc: Optional[float], capacity_kwh: Optional[float]) -> None:
        """Assign the finished quarter and add it to its day."""
        q = self._q
        if q is None:
            return
        imp, exp, chg, dis = (v / 1000.0 for v in (q.imp, q.exp, q.chg, q.dis))
        if imp + exp + chg + dis <= 0:
            return
        grid_to_bat = min(q.g2b / 1000.0, chg)
        pv_to_bat = chg - grid_to_bat
        bat_to_grid = min(q.b2g / 1000.0, dis)
        to_house = dis - bat_to_grid
        content = self.pool_grid + self.pool_pv
        share = self.pool_grid / content if content > 1e-6 else 0.0
        out_grid = dis * share
        out_pv = dis - out_grid
        # Pool: charge adds, discharge takes in proportion.
        self.pool_grid = max(0.0, self.pool_grid + grid_to_bat - out_grid)
        self.pool_pv = max(0.0, self.pool_pv + pv_to_bat - out_pv)
        # Scale to the measured content (losses shared in proportion).
        if soc is not None and capacity_kwh:
            measured = max(0.0, soc / 100.0 * capacity_kwh)
            total = self.pool_grid + self.pool_pv
            if total > 1e-6:
                f = measured / total
                self.pool_grid *= f
                self.pool_pv *= f
            else:
                self.pool_pv = measured          # unknown origin at the start: counted as PV
        d = q.start.date().isoformat()
        day = self.days.setdefault(d, {f: 0.0 for f in FIELDS})
        add = {"import": imp, "export": exp, "charge": chg, "discharge": dis, "grid_to_bat": grid_to_bat,
               "pv_to_bat": pv_to_bat, "bat_to_grid": bat_to_grid, "pv_to_grid": max(0.0, exp - bat_to_grid),
               "bat_to_house_grid": to_house * share, "bat_to_house_pv": to_house * (1 - share)}
        for k, v in add.items():
            day[k] += v
            self.totals[k] = self.totals.get(k, 0.0) + v
        if self.first is None or d < self.first:
            self.first = d
        if len(self.days) > KEEP_DAYS:
            for old in sorted(self.days)[: len(self.days) - KEEP_DAYS]:
                del self.days[old]

    # ---------------------------------------------------------------- view
    @property
    def grid_share(self) -> Optional[float]:
        """Share of grid origin in the battery content (0…1), None while empty."""
        total = self.pool_grid + self.pool_pv
        return self.pool_grid / total if total > 1e-6 else None

    def period(self, start: date, end: date) -> dict[str, float]:
        """Sum of the days start … end (inclusive)."""
        out = {f: 0.0 for f in FIELDS}
        for d, v in self.days.items():
            if start.isoformat() <= d <= end.isoformat():
                for k in FIELDS:
                    out[k] += v.get(k, 0.0)
        return {k: round(v, 3) for k, v in out.items()}

    def summary(self, today: date, kwp: Optional[float]) -> dict[str, Any]:
        """Today, this month, this year, the last 14 days and the yearly feed-in against the flat-rate limit."""
        year = self.period(today.replace(month=1, day=1), today)
        limit = kwp * PAUSCHAL_KWH_PER_KWP if kwp else None
        return {
            "grid_share_pct": round(self.grid_share * 100, 1) if self.grid_share is not None else None,
            "pool_grid_kwh": round(self.pool_grid, 2), "pool_pv_kwh": round(self.pool_pv, 2),
            "today": self.period(today, today),
            "month": self.period(today.replace(day=1), today),
            "year": year,
            "days": [[d, *(round(self.days[d].get(k, 0.0), 2) for k in ("grid_to_bat", "pv_to_bat",
                      "bat_to_house_grid", "bat_to_house_pv", "bat_to_grid"))]
                     for d in sorted(self.days)[-14:]],
            "flat_limit_kwh": round(limit, 0) if limit else None,
            "flat_used_pct": round(year["export"] / limit * 100, 1) if limit else None,
            "first": self.first,
        }

    # ---------------------------------------------------------------- store
    def to_store(self) -> dict[str, Any]:
        return {"pool": [round(self.pool_grid, 4), round(self.pool_pv, 4)],
                "days": {d: {k: round(v, 4) for k, v in day.items()} for d, day in self.days.items()},
                "totals": {k: round(v, 4) for k, v in self.totals.items()}, "first": self.first}

    @classmethod
    def from_store(cls, d: Any) -> "ShadowBalance":
        if not isinstance(d, dict):
            return cls()
        sb = cls()
        try:
            pool = d.get("pool") or [0.0, 0.0]
            sb.pool_grid, sb.pool_pv = max(0.0, float(pool[0])), max(0.0, float(pool[1]))
            sb.days = {str(k): {f: float((v or {}).get(f, 0.0)) for f in FIELDS} for k, v in (d.get("days") or {}).items()}
            sb.totals = {f: float((d.get("totals") or {}).get(f, 0.0)) for f in FIELDS}
            sb.first = d.get("first")
        except (TypeError, ValueError, IndexError):
            return cls()
        return sb
