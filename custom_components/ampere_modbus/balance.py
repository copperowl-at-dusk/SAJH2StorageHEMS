"""Daily balance learning model (part 2a, pure logic).

Input: hourly values from the Home Assistant long-term statistics – PV
generation, grid import, feed-in, battery charge and discharge (kWh per hour)
and the highest state of charge of the hour.

Per day D:
- day (PV active): hours with PV generation >= PV_HOUR_KWH
- solar surplus: feed-in + battery charge during the PV hours
  (grid charging at night therefore does not count)
- night need: house load from the end of PV generation on D to its start on
  D+1; house load = PV + import + discharge − feed-in − charge
- battery full: first PV hour with state of charge >= FULL_SOC (night-time
  grid charging does not count)
- ratio = surplus ÷ night need → day type

Absences (calendar) are evaluated separately: a day counts as absent if an
event covers at least half of its night (else of the day).  Periods of higher
demand (second calendar, e.g. parties or their preparation) mark a day if they
cover at least EXTRA_MIN_HOURS of it.  The normal means use only ordinary days
at home.  How much more the house uses during such periods is learned hour by
hour against the normal profile (``extra_factor``).

Moving means over the last days follow the seasons by themselves; single
hours are not forecast – the battery buffers those deviations.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional

PV_HOUR_KWH = 0.05      # an hour with at least this PV energy is a PV hour
MAX_KWH_PER_HOUR = 20.0  # more is a counter jump (misreading), not an energy flow
FULL_SOC = 98.0         # state of charge that counts as "full"
WINDOW = 7              # days for moving means
KEEP = 28               # days kept and shown
EXTRA_MIN_HOURS = 2.0   # a higher-demand period of at least this many hours marks the day
EXTRA_PRIOR = 1.3       # assumed consumption factor of higher-demand periods before learning
EXTRA_PRIOR_HOURS = 6.0  # weight of the assumption in hours of observed data
EXTRA_LIMITS = (0.8, 4.0)  # plausible learned factor

# Day types from much to no solar surplus.
TYPES = ("surplus", "tight", "deficit", "dark")


@dataclass
class Hour:
    """Energy values of one hour (kWh) and its highest state of charge."""

    start: datetime
    pv: float = 0.0
    imp: float = 0.0
    exp: float = 0.0
    chg: float = 0.0
    dis: float = 0.0
    soc_max: Optional[float] = None
    has_energy: bool = False   # at least one energy value present
    bad: bool = False          # implausible value (counter jump) → drop the day

    @property
    def load(self) -> float:
        """House load: PV + import + discharge − feed-in − charge (never negative)."""
        return max(0.0, self.pv + self.imp + self.dis - self.exp - self.chg)

    @property
    def solar_surplus(self) -> float:
        """Feed-in + battery charge without the share that came from the grid."""
        return self.exp + max(0.0, self.chg - self.imp)


@dataclass
class DayBalance:
    """Result for one finished day (times as "HH:MM")."""

    day: str
    pv_kwh: float
    load_kwh: float
    surplus_kwh: float
    night_kwh: Optional[float]
    night_hours: Optional[float]
    pv_start: Optional[str]
    pv_end: Optional[str]
    full_time: Optional[str]
    ratio: Optional[float]
    type: Optional[str]
    absent: bool = False
    extra: bool = False        # a higher-demand period covered at least EXTRA_MIN_HOURS

    def as_dict(self) -> dict[str, Any]:
        """Plain dict for state attributes."""
        return asdict(self)


def classify(ratio: Optional[float], surplus: float, night: Optional[float]) -> Optional[str]:
    """Day type from the surplus/night ratio; None without a night need."""
    if ratio is None or not night:
        return None
    if surplus < 0.2 * night:
        return "dark"        # dark doldrums: hardly any surplus
    if ratio >= 1.5:
        return "surplus"     # clearly more surplus than night need → shifting possible
    if ratio >= 1.0:
        return "tight"
    return "deficit"


def _pv_window(hours: list[Hour]) -> tuple[Optional[datetime], Optional[datetime]]:
    """Start of the first and end of the last PV hour (None, None without PV)."""
    pv = [h for h in hours if h.pv >= PV_HOUR_KWH]
    if not pv:
        return None, None
    return pv[0].start, pv[-1].start + timedelta(hours=1)


def _hours(a: datetime, b: datetime) -> float:
    """Real hours from a to b (0 if b is not after a); timestamps keep DST right."""
    return max(0.0, (b.timestamp() - a.timestamp()) / 3600.0)


def merge_periods(periods: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    """Overlapping or touching (start, end) periods joined, in time order."""
    out: list[tuple[datetime, datetime]] = []
    for a, b in sorted(periods):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _covered(a: datetime, b: datetime, absences: list[tuple[datetime, datetime]]) -> float:
    """Share of the period a–b covered by absences (0…1); timestamps keep DST right."""
    total = b.timestamp() - a.timestamp()
    if total <= 0:
        return 0.0
    cov = 0.0
    for s, e in absences:
        cov += max(0.0, min(e.timestamp(), b.timestamp()) - max(s.timestamp(), a.timestamp()))
    return min(1.0, cov / total)


def daily_balances(hours: list[Hour], today: date,
                   absences: Optional[list[tuple[datetime, datetime]]] = None,
                   extras: Optional[list[tuple[datetime, datetime]]] = None) -> list[DayBalance]:
    """Daily balances up to yesterday (today is not finished yet).

    Args:
        hours: hourly values of the last weeks, any order.
        today: local date of today.
        absences: (start, end) of absence calendar events.
        extras: (start, end) of higher-demand calendar events.

    Returns:
        At most KEEP days, oldest first.
    """
    # Group the hours by local day.
    absences = absences or []
    extras = merge_periods(extras or [])
    by_day: dict[date, list[Hour]] = {}
    for h in sorted(hours, key=lambda x: x.start):
        by_day.setdefault(h.start.date(), []).append(h)
    days = sorted(d for d in by_day if d < today)
    out: list[DayBalance] = []
    for d in days:
        hs = by_day[d]
        # Need almost all hours and no counter jump.
        if sum(1 for h in hs if h.has_energy) < 20 or any(h.bad for h in hs):
            continue         # incomplete or disturbed day
        # PV window and the day's energies.
        a, b = _pv_window(hs)
        pv = sum(h.pv for h in hs)
        load = sum(h.load for h in hs)
        surplus = sum(h.solar_surplus for h in hs if a and a <= h.start < b) if a else 0.0
        # Night from PV end today to PV start tomorrow.
        night = night_h = None
        nxt = by_day.get(d + timedelta(days=1), [])
        a2, _ = _pv_window(nxt)
        if b and a2:
            span = [h for h in hs + nxt if b <= h.start < a2]
            hours_real = (a2.timestamp() - b.timestamp()) / 3600   # real hours across DST changes
            if len(span) >= 0.8 * hours_real and not any(h.bad for h in span):
                night = sum(h.load for h in span)
                night_h = hours_real
        # only PV hours: full because of night-time grid charging does not count
        full = next((h.start for h in hs if a and a <= h.start < b
                     and h.soc_max is not None and h.soc_max >= FULL_SOC), None)
        ratio = round(surplus / night, 2) if night else None
        # Absent if at least half of the night (or of the day) is covered.
        if b and a2:
            absent = _covered(b, a2, absences) >= 0.5
        else:
            day0 = hs[0].start.replace(hour=0, minute=0, second=0, microsecond=0)
            absent = _covered(day0, day0 + timedelta(days=1), absences) >= 0.5
        # Higher demand: an event of at least EXTRA_MIN_HOURS overlaps the day by at least an hour
        # (an evening across midnight marks both days if each has an hour of it).
        d0 = hs[0].start.replace(hour=0, minute=0, second=0, microsecond=0)
        d1 = d0 + timedelta(days=1)
        extra = any(_hours(a, b) >= EXTRA_MIN_HOURS and _hours(max(a, d0), min(b, d1)) >= 1.0
                    for a, b in extras)
        out.append(DayBalance(
            day=d.isoformat(), pv_kwh=round(pv, 2), load_kwh=round(load, 2), surplus_kwh=round(surplus, 2),
            night_kwh=round(night, 2) if night is not None else None,
            night_hours=round(night_h, 1) if night_h is not None else None,
            pv_start=f"{a:%H:%M}" if a else None, pv_end=f"{b:%H:%M}" if b else None,
            full_time=f"{full:%H:%M}" if full else None,
            ratio=ratio, type=classify(ratio, surplus, night), absent=absent, extra=extra,
        ))
    return out[-KEEP:]


def _mean(vals: list[float]) -> Optional[float]:
    """Mean of the values that are not None (rounded), None if there are none."""
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 2) if vals else None


def summary(days: list[DayBalance], window: int = WINDOW) -> dict[str, Any]:
    """Moving means over the last ``window`` days at home, plus absence means."""
    # Days at home and away are averaged separately; days with higher demand stay out.
    home = [d for d in days if not d.absent and not d.extra]
    away = [d for d in days if d.absent]
    recent = home[-window:]
    nights = [d for d in recent if d.night_kwh is not None and d.night_hours]
    night = _mean([d.night_kwh for d in nights])
    surplus = _mean([d.surplus_kwh for d in recent])
    per_hour = _mean([d.night_kwh / d.night_hours for d in nights])
    # Mean time the battery got full.
    full_minutes = [int(d.full_time[:2]) * 60 + int(d.full_time[3:]) for d in recent if d.full_time]
    full_mean = None
    if full_minutes:
        m = round(sum(full_minutes) / len(full_minutes))
        full_mean = f"{m // 60:02d}:{m % 60:02d}"
    ratio = round(surplus / night, 2) if night and surplus is not None else None
    # At least three days are needed before a day type is given.
    return {
        "learned_days": len(days),
        "window_days": len(recent),
        "night_kwh": night,
        "night_hours": _mean([d.night_hours for d in nights]),
        "night_kw": per_hour,
        "need_12h_kwh": round(per_hour * 12, 2) if per_hour else None,
        "surplus_kwh": surplus,
        "load_kwh": _mean([d.load_kwh for d in recent]),
        "pv_kwh": _mean([d.pv_kwh for d in recent]),
        "ratio": ratio,
        "type": classify(ratio, surplus or 0.0, night) if len(recent) >= 3 else "learning",
        "full_days": len(full_minutes),
        "full_time_mean": full_mean,
        "absent_days": len(away),
        "extra_days": sum(1 for d in days if d.extra and not d.absent),
        "absent_night_kwh": _mean([d.night_kwh for d in away[-window:] if d.night_kwh is not None]),
        "absent_night_kw": _mean([d.night_kwh / d.night_hours for d in away[-window:]
                                  if d.night_kwh is not None and d.night_hours]),
    }


def stored_days_valid(days: list[DayBalance], today: date) -> bool:
    """Plausibility check of restored days; False means: drop them and learn again.

    Checks: finished days only (before today), no duplicates, ascending order,
    energies within physical limits, "HH:MM" times and known day types.
    """
    seen: set[str] = set()
    previous = ""
    for d in days:
        try:
            day = date.fromisoformat(d.day)
        except (TypeError, ValueError):
            return False
        # Only finished days, each once, in ascending order.
        if day >= today or d.day in seen or d.day < previous:
            return False
        seen.add(d.day)
        previous = d.day
        # A home system cannot move more than MAX_KWH_PER_HOUR in every hour of a day.
        for value in (d.pv_kwh, d.load_kwh, d.surplus_kwh, d.night_kwh):
            if value is not None and not 0 <= float(value) <= 24 * MAX_KWH_PER_HOUR:
                return False
        for text in (d.pv_start, d.pv_end, d.full_time):
            if text is not None and not (len(text) == 5 and text[2] == ":" and text[:2].isdigit() and text[3:].isdigit()):
                return False
        if d.type is not None and d.type not in TYPES:
            return False
    return True


def in_periods(moment: datetime, periods: list[tuple[datetime, datetime]]) -> bool:
    """True if ``moment`` lies inside one of the (start, end) periods."""
    return any(a <= moment < b for a, b in periods)


def extra_factor(hours: list[Hour], normal_load: list[float],
                 periods: list[tuple[datetime, datetime]], now: datetime) -> tuple[float, float, int]:
    """Learned consumption factor of higher-demand periods.

    Compares the real house load in past hours inside the periods with the
    normal profile of the same hours of day. Until enough hours are known the
    result leans on EXTRA_PRIOR (weighted like EXTRA_PRIOR_HOURS of data).

    Args:
        hours: hourly values of the last weeks.
        normal_load: normal consumption per hour of day (kWh, index 0 … 23).
        periods: (start, end) of the higher-demand events.
        now: current time; only finished hours count.

    Returns:
        (factor, observed hours, observed periods).
    """
    seen_hours, used = 0.0, set()
    real = expected = 0.0
    for h in hours:
        if not h.has_energy or h.bad or h.start + timedelta(hours=1) > now:
            continue
        for i, (a, b) in enumerate(periods):
            if a <= h.start < b:
                real += h.load
                expected += normal_load[h.start.hour] if 0 <= h.start.hour < len(normal_load) else 0.0
                seen_hours += 1
                used.add(i)
                break
    per_hour = (sum(normal_load) / len(normal_load)) if normal_load else 0.0
    if per_hour <= 0:
        return EXTRA_PRIOR, seen_hours, len(used)
    prior_w = EXTRA_PRIOR_HOURS * per_hour
    factor = (real + EXTRA_PRIOR * prior_w) / (expected + prior_w)
    lo, hi = EXTRA_LIMITS
    return round(max(lo, min(hi, factor)), 2), seen_hours, len(used)
