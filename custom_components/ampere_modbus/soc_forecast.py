"""State-of-charge forecast for predictive grid charging (pure logic, no Home Assistant imports).

Classic grid charging looks at the state of charge *now* and fills the gap to
the target.  It does not see that the house keeps consuming until the cheap
interval comes, nor that the battery may run empty *before* it.

The forecast here simulates the battery in 15-minute steps up to the end of
the known prices:

- house consumption per hour of day: learned from the long-term statistics
  (mean of the recent days at home, plus a safety margin; absence days have
  their own profile),
- PV per hour of day: from the forecast interface if available, else the
  mean of the recent days,
- the battery covers what PV does not, down to its discharge floor; what it
  cannot cover comes from the grid ("unserved"),
- PV surplus charges the battery up to 100 %.

Predictive selection then takes the cheapest intervals that pass their own
threshold, in small chunks, and keeps a chunk only if it really replaces grid
energy that would otherwise be bought at a price that makes the chunk pay
off (later price × efficiency − minimum spread ≥ chunk price).  Grid charging
never goes above the target state of charge.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Optional

STEP = timedelta(minutes=15)   # simulation step
PROFILE_DAYS = 14              # days used for the consumption profile
PV_DAYS = 7                    # days used for the PV profile (follows the season faster)
MIN_DAYS = 3                   # fewer complete days: no profile
MAX_PASSES = 4                 # selection rounds (× 4 blocks at most)
HOLD_MIN_GAIN_CT = 5.0         # a hold must save at least this much in total …
HOLD_MIN_GAIN_PER_KWH = 1.0    # … and at least this per kWh taken from the grid (each hold costs writes)


@dataclass
class Profile:
    """Mean energy per hour of day (kWh, index 0 … 23)."""

    load: list[float]
    pv: list[float]
    days: int
    absent_load: Optional[list[float]] = None
    absent_days: int = 0

    def as_dict(self) -> dict[str, Any]:
        """Plain dict for storage and attributes."""
        return {"load": self.load, "pv": self.pv, "days": self.days,
                "absent_load": self.absent_load, "absent_days": self.absent_days}

    @classmethod
    def from_dict(cls, data: Any) -> Optional["Profile"]:
        """Profile from a stored dict; None if it is not plausible."""
        try:
            load = [float(x) for x in data["load"]]
            pv = [float(x) for x in data["pv"]]
            absent = data.get("absent_load")
            absent = [float(x) for x in absent] if absent else None
            if len(load) != 24 or len(pv) != 24 or (absent and len(absent) != 24):
                return None
            if any(v < 0 or v > 20 for v in load + pv + (absent or [])):
                return None
            return cls(load, pv, int(data.get("days") or 0), absent, int(data.get("absent_days") or 0))
        except (KeyError, TypeError, ValueError):
            return None


def hourly_profile(hours: list[Any], today: date, absent_days: Optional[set[str]] = None,
                   skip_days: Optional[set[str]] = None) -> Optional[Profile]:
    """Consumption and PV profile per hour of day from complete past days.

    Args:
        hours: ``balance.Hour`` records of the last weeks (load and pv in kWh).
        today: local date; today is not complete and is skipped.
        absent_days: ISO dates of absence days (from the daily balances).
        skip_days: ISO dates left out of the consumption profiles (higher-demand days).

    Returns:
        The profile, or None with fewer than MIN_DAYS complete days at home.
    """
    absent_days = absent_days or set()
    skip_days = skip_days or set()
    by_day: dict[date, list[Any]] = {}
    for h in hours:
        by_day.setdefault(h.start.date(), []).append(h)
    # Complete, undisturbed days only (the same rule as the daily balance).
    good = sorted(d for d, hs in by_day.items()
                  if d < today and sum(1 for h in hs if h.has_energy) >= 20 and not any(h.bad for h in hs))
    usual = [d for d in good if d.isoformat() not in skip_days]
    home = [d for d in usual if d.isoformat() not in absent_days][-PROFILE_DAYS:]
    away = [d for d in usual if d.isoformat() in absent_days][-PROFILE_DAYS:]
    if len(home) < MIN_DAYS:
        return None

    def mean_by_hour(days: list[date], attr: str) -> list[float]:
        """Mean of one value per hour of day over the given days."""
        sums, counts = [0.0] * 24, [0] * 24
        for d in days:
            for h in by_day[d]:
                if h.has_energy:
                    sums[h.start.hour] += getattr(h, attr)
                    counts[h.start.hour] += 1
        return [round(s / c, 3) if c else 0.0 for s, c in zip(sums, counts)]

    return Profile(
        load=mean_by_hour(home, "load"), pv=mean_by_hour(good[-PV_DAYS:], "pv"), days=len(home),
        absent_load=mean_by_hour(away, "load") if len(away) >= 2 else None, absent_days=len(away),
    )


@dataclass
class SimResult:
    """Outcome of one simulation run."""

    times: list[datetime] = field(default_factory=list)   # step starts
    soc: list[float] = field(default_factory=list)        # state of charge at each step start, %
    unserved: list[float] = field(default_factory=list)   # grid energy for the house per step, kWh
    charged: list[float] = field(default_factory=list)    # battery-side energy from grid charging per step, kWh
    spilled: list[float] = field(default_factory=list)    # PV surplus that did not fit into the battery per step, kWh
    soc_end: Optional[float] = None
    first_empty: Optional[datetime] = None                 # first step the battery cannot cover the house
    min_soc: Optional[float] = None
    min_at: Optional[datetime] = None
    end_kwh: float = 0.0                                   # usable energy left at the end, kWh


@dataclass
class SimInput:
    """Battery and house for the simulation."""

    now: datetime
    end: datetime
    soc: float                      # %
    capacity_kwh: float
    floor_soc: float                # discharge floor, %
    target_soc: float               # grid charging stops here, %
    profile: Profile
    efficiency: float = 0.90        # round trip
    margin: float = 0.10            # safety margin on consumption
    absent: bool = False
    pv_at: Optional[Callable[[datetime], Optional[float]]] = None   # PV forecast in kW
    # Calendar per moment: (absent, factor on consumption). Replaces ``absent`` when given,
    # so an absence or a party on another day only changes the steps it covers.
    load_at: Optional[Callable[[datetime], tuple[bool, float]]] = None


def simulate(inp: SimInput, charges: Optional[dict[datetime, float]] = None,
             caps: Optional[dict[datetime, float]] = None,
             holds: Optional[set[datetime]] = None) -> SimResult:
    """Simulate the battery from ``now`` to ``end``.

    Args:
        inp: battery, profile and forecast.
        charges: battery-side energy (kWh) added by grid charging, per step start.
        caps: per step start, the state of charge (%) grid charging stops at in that step
            (reserve charging stops at the reserve); default the target.
        holds: step starts in which the battery holds its charge: the house runs on the
            grid and PV surplus is not stored (a charge window at minimal power).

    Returns:
        State of charge per step, unserved house energy per step and summary values.
    """
    charges = charges or {}
    eta = max(0.5, min(1.0, inp.efficiency)) ** 0.5          # one way (charge or discharge)
    cap = inp.capacity_kwh
    e = inp.soc / 100.0 * cap
    floor_e = inp.floor_soc / 100.0 * cap
    target_e = max(floor_e, inp.target_soc / 100.0 * cap)
    caps = caps or {}
    holds = holds or set()
    away_prof = inp.profile.absent_load or inp.profile.load
    res = SimResult()
    # Steps start at the current quarter hour; the first step is shortened to "now".
    # Steps run in UTC (daylight saving changes neither add nor drop an hour);
    # local time is only used for the hour of day and the reported times.
    tz = inp.now.tzinfo
    now_u = inp.now.astimezone(timezone.utc)
    end_u = inp.end.astimezone(timezone.utc)
    t_u = now_u.replace(minute=now_u.minute - now_u.minute % 15, second=0, microsecond=0)
    while t_u < end_u:
        t_next_u = t_u + STEP
        t = t_u.astimezone(tz)
        t_next = t_next_u.astimezone(tz)
        hours = (t_next_u - max(t_u, now_u)).total_seconds() / 3600.0
        res.times.append(t)
        res.soc.append(round(e / cap * 100.0, 2))
        # Grid charging in this step (never above the target).
        add = charges.get(t, 0.0)
        got = 0.0
        stop_e = max(floor_e, caps[t] / 100.0 * cap) if t in caps else target_e
        if add > 0 and e < stop_e:
            got = min(stop_e, e + add * hours / (STEP.total_seconds() / 3600.0)) - e
            e += got
        res.charged.append(round(got, 4))
        # House and PV in this step.
        absent, factor = inp.load_at(t) if inp.load_at else (inp.absent, 1.0)
        prof = away_prof if absent else inp.profile.load
        load = prof[t.hour] * max(0.0, factor) * (1.0 + inp.margin) * hours
        pv_kw = inp.pv_at(t) if inp.pv_at else None
        pv = (pv_kw if pv_kw is not None else inp.profile.pv[t.hour]) * hours
        net = load - pv
        unserved = 0.0
        spill = 0.0
        held = t in holds and add <= 0
        if (add > 0 or held) and net > 0:
            # While charging from the grid (or holding) the house is supplied from the grid.
            unserved = net
        elif held:
            spill = -net if net < 0 else 0.0   # holding: PV surplus is not stored (fed in)
        elif net > 0:
            # The battery covers the rest of the house down to its floor.
            avail = max(0.0, e - floor_e) * eta
            cover = min(net, avail)
            e -= cover / eta
            unserved = net - cover
            if unserved > 1e-6 and res.first_empty is None:
                res.first_empty = t
        else:
            # PV surplus charges the battery up to 100 %; the rest is fed into the grid.
            room = max(0.0, cap - e)
            stored = min(room, -net * eta)
            spill = -net - stored / eta if eta > 0 else 0.0
            e += stored
        res.unserved.append(round(unserved, 4))
        res.spilled.append(round(max(0.0, spill), 4))
        soc = e / cap * 100.0
        if res.min_soc is None or soc < res.min_soc:
            res.min_soc, res.min_at = round(soc, 1), t_next
        t_u = t_next_u
    res.soc_end = round(e / cap * 100.0, 1)
    res.end_kwh = max(0.0, e - floor_e)
    return res


def _cached(fn: Optional[Callable[[datetime], Any]]) -> Optional[Callable[[datetime], Any]]:
    """The same function with one lookup per moment (None stays None)."""
    if fn is None:
        return None
    memo: dict[datetime, Any] = {}

    def look(t: datetime) -> Any:
        """Cached value at ``t``."""
        if t not in memo:
            memo[t] = fn(t)
        return memo[t]
    return look


def select_predictive(sim: SimInput, candidates: list[Any], price_at: Callable[[datetime], Optional[float]],
                      charge_kw: float, min_spread: float, slot_hours: Callable[[Any], float],
                      fixed: Optional[dict[Any, float]] = None, hold_slots: Optional[list[Any]] = None,
                      ) -> tuple[dict[datetime, float], SimResult, SimResult, set[datetime]]:
    """Choose the intervals for grid charging from the forecast.

    The charger runs at full power in a chosen interval (the battery stops at
    the target), and meanwhile the house runs on the grid.  A block of
    neighbouring intervals is grown around its cheapest interval; each size is
    valued in money:

        gain = Σ (grid energy avoided later × its price) − charging cost
               − minimum spread × energy bought for charging

    The best block with a positive gain is taken, then the next, until no block
    gains anything.  The evaluation uses whole blocks because a single quarter
    hour alone is useless: its charge would be used up in the next cheap
    quarter hour.

    Args:
        sim: simulation input.
        candidates: price intervals (start, end, price) that pass their own threshold.

    Energy left in the battery at the end of the known prices is credited at
    the cheapest known price (its replacement value).  Lost
    feed-in revenue (PV that no longer fits in the battery) is not valued.
        price_at: grid price in ct/kWh at a moment (None outside the known prices).
        charge_kw: grid charging power.
        min_spread: minimum gain in ct per kWh bought.
        slot_hours: remaining hours of an interval.

        fixed: intervals that must charge anyway (reserve charging), each with the
            state of charge it stops at; the choice above builds on them.
        hold_slots: intervals in which holding the charge may pay off (no discharge,
            the house runs on the grid). After the charging choice they are tried
            cheapest first and kept if they save money: the stored energy is then used
            in later, dearer intervals instead.

    Returns:
        Battery-side charging energy per step start (chosen and fixed intervals),
        the simulation without and with charging, and the step starts held.
    """
    eta = max(0.5, min(1.0, sim.efficiency)) ** 0.5
    # The simulation runs many times over the same steps: look up calendar and PV once per moment.
    sim = replace(sim, load_at=_cached(sim.load_at), pv_at=_cached(sim.pv_at))
    base = simulate(sim)
    step_h = STEP.total_seconds() / 3600.0
    full_step = charge_kw * step_h * eta                     # battery side per full step
    # Precomputed once: price per step and the steps of each candidate interval.
    step_price = [price_at(t) for t in base.times]
    known = sorted(p for p in step_price if p is not None)
    # Energy left at the end is worth what it would cost to buy again in the cheapest known
    # interval (replacement value): charging does not lose value near the end of the prices,
    # but the end alone is no reason to charge.
    end_price = known[0] if known else 0.0
    fixed = fixed or {}
    every = list(candidates) + list(fixed) + list(hold_slots or [])
    slot_steps = {id(slot): [t for t in base.times if slot.start <= t < slot.end] for slot in every}
    # Reserve steps stop at the reserve, unless the interval is also chosen for price reasons.
    fixed_caps = {t: soc for slot, soc in fixed.items() for t in slot_steps.get(id(slot), ())}

    def charges_for(chosen: list[Any]) -> dict[datetime, float]:
        """Full charging power in every step of the chosen and the fixed intervals."""
        out: dict[datetime, float] = {}
        for slot in list(fixed) + list(chosen):
            for t in slot_steps.get(id(slot), ()):
                out[t] = full_step
        return out

    def caps_for(chosen: list[Any]) -> dict[datetime, float]:
        """Stop levels of the reserve steps that are not also chosen for price."""
        own = {t for slot in chosen for t in slot_steps.get(id(slot), ())}
        return {t: v for t, v in fixed_caps.items() if t not in own}

    def sim_with(chosen: list[Any], held: Optional[set[datetime]] = None) -> SimResult:
        """Simulation with the chosen and fixed charging and the held steps."""
        return simulate(sim, charges_for(chosen), caps_for(chosen), held)

    def value(res: SimResult) -> float:
        """Money (ct) for the grid in this simulation: house energy plus charging energy,
        minus the value of the energy left in the battery at the end."""
        total = 0.0
        for p, u, c in zip(step_price, res.unserved, res.charged):
            if p is None:
                continue
            total += u * p + (c / eta) * p
        return total - res.end_kwh * eta * end_price

    def bought(res: SimResult) -> float:
        """Grid energy bought for charging (kWh)."""
        return sum(res.charged) / eta

    # Runs of neighbouring candidate intervals.
    runs: list[list[Any]] = []
    for slot in sorted(candidates, key=lambda x: x.start):
        if runs and runs[-1][-1].end == slot.start:
            runs[-1].append(slot)
        else:
            runs.append([slot])

    chosen: list[Any] = []
    current = sim_with([]) if fixed else base
    cur_value, cur_bought = value(current), bought(current)
    for _ in range(MAX_PASSES * 4):
        best = None
        for run in runs:
            free = [x for x in run if x not in chosen]
            if not free:
                continue
            # Grow a block around the cheapest free interval of the run.
            i = run.index(min(free, key=lambda x: (x.price, x.start)))
            lo = hi = i
            while True:
                block = [x for x in run[lo:hi + 1] if x not in chosen]
                res = sim_with(chosen + block)
                extra = bought(res) - cur_bought
                gain = cur_value - value(res) - min_spread * max(0.0, extra)
                if extra > 1e-6 and (best is None or gain > best[0]):
                    best = (gain, block, res)
                # Extend to the cheaper neighbour.
                left = run[lo - 1] if lo > 0 else None
                right = run[hi + 1] if hi + 1 < len(run) else None
                if left is None and right is None:
                    break
                if right is None or (left is not None and left.price <= right.price):
                    lo -= 1
                else:
                    hi += 1
        if best is None or best[0] <= 1e-6:
            break
        chosen += best[1]
        current = best[2]
        cur_value, cur_bought = value(current), bought(current)
    # Holding: cheapest first, each interval once; kept only if it saves money (minus the spread
    # per kWh moved to the grid). Without a later shortage holding never pays: the energy left at
    # the end is only worth the cheapest known price.
    # A grown block may contain intervals that do not charge at all (the battery is at the target):
    # only intervals that really charge are written as charge windows, so only they stay chosen.
    really = {t for t, c in zip(current.times, current.charged) if c > 1e-6}
    kept = [x for x in chosen if any(t in really for t in slot_steps.get(id(x), ()))]
    if len(kept) != len(chosen):
        chosen = kept
        current = sim_with(chosen)
        cur_value = value(current)
    held: set[datetime] = set()
    busy = {t for t, c in charges_for(chosen).items() if c > 0}
    for slot in sorted(hold_slots or [], key=lambda x: (x.price, x.start)):
        steps = {t for t in slot_steps.get(id(slot), ()) if t not in busy}
        if not steps:
            continue
        res = sim_with(chosen, held | steps)
        # Energy the house now takes from the grid in these steps instead of from the battery.
        moved = sum(u - u0 for t, u, u0 in zip(res.times, res.unserved, current.unserved) if t in steps)
        gain = cur_value - value(res) - min_spread * max(0.0, moved)
        if moved > 1e-6 and gain >= max(HOLD_MIN_GAIN_CT, HOLD_MIN_GAIN_PER_KWH * moved):
            held |= steps
            current, cur_value = res, value(res)
    charges = {t: c for t, c in zip(current.times, current.charged) if c > 0}
    return charges, base, current, held
