"""Signal archive: actual values, forecasts and states per quarter hour (pure logic, no Home Assistant).

The archive keeps ``KEEP_DAYS`` days of one value per quarter hour and signal.  Days are UTC
days (no gaps or doubles at daylight saving changes); a day is a list of 96 values, ``None``
where nothing was recorded.  Forecast signals carry their lead time in the name
(``pv@24h`` = what the forecast said 24 hours before the quarter began), so learning shows
as the distance between forecast and actual shrinking over the weeks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable, Optional

KEEP_DAYS = 180
QUARTER = timedelta(minutes=15)
LEADS = {"24h": timedelta(hours=24), "6h": timedelta(hours=6), "1h": timedelta(hours=1)}
MAX_SPAN = timedelta(days=31)          # longest period of one query

# Categorical states are stored as small numbers (index in these lists, starting at 1).
PLAN_STATES = ["off", "no_prices", "no_data", "full", "enough", "waiting", "planned", "charging", "holding"]
DAY_TYPES = ["learning", "surplus", "tight", "deficit", "dark"]


def quarter_of(t: datetime) -> tuple[str, int]:
    """(UTC day, index 0…95) of the quarter hour that contains ``t``."""
    u = t.astimezone(timezone.utc)
    return u.date().isoformat(), (u.hour * 60 + u.minute) // 15


def quarter_start(t: datetime) -> datetime:
    """Start of the quarter hour that contains ``t`` (UTC)."""
    u = t.astimezone(timezone.utc)
    return u.replace(minute=u.minute - u.minute % 15, second=0, microsecond=0)


def code(value: Optional[str], names: list[str]) -> Optional[int]:
    """Number of a categorical state (1-based), None if unknown."""
    return names.index(value) + 1 if value in names else None


@dataclass
class Accumulator:
    """Mean of live samples within the running quarter hour."""

    quarter: Optional[datetime] = None
    sums: dict[str, float] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)
    last: dict[str, float] = field(default_factory=dict)

    def add(self, now: datetime, values: dict[str, Optional[float]]) -> Optional[tuple[datetime, dict[str, float]]]:
        """Add one sample; returns (quarter, means) of the previous quarter when a new one begins."""
        q = quarter_start(now)
        done = None
        if self.quarter is not None and q != self.quarter:
            done = (self.quarter, self.means())
            self.sums, self.counts, self.last = {}, {}, {}
        self.quarter = q
        for k, v in values.items():
            if v is None:
                continue
            self.sums[k] = self.sums.get(k, 0.0) + float(v)
            self.counts[k] = self.counts.get(k, 0) + 1
            self.last[k] = float(v)
        return done

    def means(self) -> dict[str, float]:
        return {k: self.sums[k] / self.counts[k] for k in self.sums if self.counts.get(k)}


@dataclass
class SignalArchive:
    """Per signal and UTC day 96 values."""

    days: dict[str, dict[str, list]] = field(default_factory=dict)   # day → signal → 96 values

    def put(self, name: str, t: datetime, value: Optional[float], digits: int = 3, keep: bool = False) -> None:
        """Store a value for the quarter hour that contains ``t``.

        ``keep``: do not overwrite an existing value (used for backfill, live data wins).
        """
        if value is None:
            return
        day, i = quarter_of(t)
        row = self.days.setdefault(day, {}).setdefault(name, [None] * 96)
        if keep and row[i] is not None:
            return
        row[i] = round(float(value), digits)

    def get(self, name: str, t: datetime) -> Optional[float]:
        day, i = quarter_of(t)
        row = self.days.get(day, {}).get(name)
        return row[i] if row else None

    def series(self, names: Iterable[str], start: datetime, end: datetime) -> dict[str, list]:
        """Values from start to end per signal as [[epoch ms, value], …] (only recorded quarters)."""
        out: dict[str, list] = {n: [] for n in names}
        t = quarter_start(start)
        end_u = end.astimezone(timezone.utc)
        while t < end_u:
            day, i = quarter_of(t)
            row = self.days.get(day)
            if row:
                ms = int(t.timestamp() * 1000)
                for n in out:
                    v = row.get(n)
                    if v and v[i] is not None:
                        out[n].append([ms, v[i]])
            t += QUARTER
        return out

    def names(self) -> list[str]:
        return sorted({n for d in self.days.values() for n in d})

    def oldest(self) -> Optional[str]:
        return min(self.days) if self.days else None

    def trim(self, today: date, keep_days: int = KEEP_DAYS) -> int:
        """Drop days older than ``keep_days``; returns how many were dropped."""
        limit = (today - timedelta(days=keep_days)).isoformat()
        old = [d for d in self.days if d < limit]
        for d in old:
            del self.days[d]
        return len(old)

    def as_dict(self) -> dict[str, Any]:
        return {"v": 1, "days": self.days}

    @classmethod
    def from_dict(cls, data: Optional[dict[str, Any]]) -> "SignalArchive":
        days = {}
        for day, sig in ((data or {}).get("days") or {}).items():
            if isinstance(sig, dict):
                days[str(day)] = {str(n): list(v)[:96] + [None] * max(0, 96 - len(v)) for n, v in sig.items()
                                  if isinstance(v, list)}
        return cls(days=days)


def lead_targets(now: datetime) -> dict[str, datetime]:
    """Quarter hours whose forecast is recorded now, per lead time (the forecast made now for then)."""
    q = quarter_start(now)
    return {lead: q + delta for lead, delta in LEADS.items()}
