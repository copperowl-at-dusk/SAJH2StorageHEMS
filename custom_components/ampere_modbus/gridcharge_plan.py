"""Grid charging planner (pure logic, no Home Assistant imports).

Idea: compute how much energy is missing up to the target state of charge and
pick the cheapest price intervals (hours or quarter hours) from the known
day-ahead prices to cover exactly that amount.

Modes
- off:   no grid charging
- limit: only intervals at or below the user's price limit, cheapest first
- auto:  only intervals that pay off: price <= reference × efficiency − minimum
         spread, where the reference is the 75th percentile of the *later*
         prices, i.e. the level of the expensive hours the battery replaces.

An optional PV forecast (kWh) lowers the target so there is room for solar.

Reserve charging (modes limit and auto): if the reserve (on-grid discharge
limit 0x3644) is above the state of charge, the missing energy is charged in
the cheapest known intervals up to a deadline, whatever the price (optional
price cap). The charge stops at the reserve unless the interval also pays off.

Holding (predictive mode only): in cheap intervals the battery may keep its
charge for later, dearer hours; the house then runs on the grid. An interval is
held only if the forecast shows that it saves money.
All user-visible texts come from ``i18n`` in the language passed in ``lang``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Iterable, Optional

# The translation module is imported relatively inside the integration and
# directly when the tests load this file on its own.
try:
    from .i18n import fnum, msg, render
    from .soc_forecast import Profile, SimInput, select_predictive
except ImportError:  # pragma: no cover - standalone use in tests
    from i18n import fnum, msg, render
    from soc_forecast import Profile, SimInput, select_predictive

# Valid planner modes.
MODES = ("off", "limit", "auto")
# A running interval is only used if at least 5 minutes of it remain.
MIN_SLOT_REST = timedelta(minutes=5)
# Below this missing energy (kWh) the battery counts as full.
FULL_EPSILON_KWH = 0.05
# Reserve charging: default deadline and the shortest window used when it has passed.
RESERVE_DEFAULT = timedelta(hours=12)
RESERVE_MIN = timedelta(hours=2)
# A reached reserve is charged again only once it is this much below (no on/off at the reserve).
RESERVE_REENGAGE_SOC = 3.0

SIM_MIN_HORIZON = timedelta(hours=36)   # shortest look-ahead of the state-of-charge forecast

@dataclass(frozen=True)
class PriceSlot:
    """One price interval: start, end and gross price in ct/kWh."""

    start: datetime
    end: datetime
    price: float

    def contains(self, moment: datetime) -> bool:
        """True if ``moment`` lies inside this interval (end exclusive)."""
        return self.start <= moment < self.end


@dataclass
class PlanInput:
    """Everything the planner needs for one decision."""

    now: datetime
    slots: list[PriceSlot]
    mode: str = "off"
    soc: Optional[float] = None          # current state of charge in %
    capacity_kwh: Optional[float] = None  # usable battery capacity
    target_soc: float = 80.0             # target state of charge in %
    charge_kw: float = 3.0               # grid charging power
    price_limit: float = 20.0            # ct/kWh, used in mode "limit"
    min_spread: float = 5.0              # ct/kWh, used in mode "auto"
    efficiency: float = 0.90             # round trip grid → battery → house
    pv_forecast_kwh: Optional[float] = None  # expected PV energy
    pv_credit: float = 50.0              # share of the forecast credited, %
    floor_soc: float = 0.0               # the target never goes below this
    lang: str = "en"                     # language of the messages
    # Predictive charging (optional): forecast the state of charge from the learned consumption.
    predictive: bool = False
    profile: Optional[Profile] = None    # consumption and PV per hour of day
    discharge_floor: float = 10.0        # the battery does not discharge below this, %
    margin: float = 0.10                 # safety margin on the learned consumption
    absent: bool = False                 # absence: use the absence profile
    pv_at: Optional[Any] = None          # PV forecast in kW at a moment (callable) or None
    load_at: Optional[Any] = None        # calendar per moment: (absent, consumption factor)
    # Reserve charging: reach this state of charge by the deadline (None = off).
    reserve_soc: Optional[float] = None
    reserve_deadline: Optional[datetime] = None
    reserve_max_price: float = 0.0       # ct/kWh, 0 = no cap
    hold: bool = False                   # holding allowed (predictive mode)
    # Own price forecast (R05): cautious estimated prices (P10) after the known prices. They value the
    # grid energy the forecast needs there; grid charging is still planned only in known intervals.
    est_slots: list[PriceSlot] = field(default_factory=list)
    show_est_slots: list[PriceSlot] = field(default_factory=list)   # estimates for the chart only (never decide)
    reserve_active: bool = False         # a reserve window is running (no hysteresis then)
    # Power shaping: charge_kw is the maximum; the cheapest interval of a block gets full power,
    # equally priced ones share the energy at lower power (later ones first), never below min_charge_kw.
    shape_power: bool = False
    min_charge_kw: float = 0.0


@dataclass
class PlanResult:
    """Outcome of one planning run."""

    status: str                      # off | no_prices | no_data | full | enough | waiting | planned | charging | holding
    message: str                     # explanation in the language of PlanInput.lang
    parts: list = field(default_factory=list)  # the same, language-neutral (i18n.msg parts)
    selected: list[PriceSlot] = field(default_factory=list)
    need_kwh: float = 0.0            # energy missing in the battery
    grid_kwh: float = 0.0            # planned energy drawn from the grid
    est_cost_eur: float = 0.0        # planned cost
    avg_price: Optional[float] = None
    reference_price: Optional[float] = None
    threshold: Optional[float] = None
    target_eff: Optional[float] = None   # target after the PV credit
    current_price: Optional[float] = None
    current_block: Optional[tuple[datetime, datetime]] = None
    next_block: Optional[tuple[datetime, datetime]] = None
    slot_thresholds: dict = field(default_factory=dict)   # start → "pays off up to" price, ct/kWh
    est_thresholds: dict = field(default_factory=dict)    # the same for estimated hours (display only)
    show_thresholds: dict = field(default_factory=dict)   # known intervals with the estimate, when it does not count
    predictive: bool = False             # the forecast decided (not the gap to the target)
    soc_forecast: list = field(default_factory=list)       # [(time, soc %)] with the plan
    soc_forecast_base: list = field(default_factory=list)  # [(time, soc %)] without grid charging
    empty_at: Optional[datetime] = None  # without grid charging the battery would be empty here
    shortfall_kwh: float = 0.0           # house energy the battery could not cover (forecast)
    shortfall_after_kwh: Optional[float] = None   # the same with the planned grid charging
    spill_after_kwh: Optional[float] = None       # PV fed in because the battery is full (with the plan)
    reserve_need_kwh: float = 0.0        # energy missing up to the reserve
    reserve_slots: list[PriceSlot] = field(default_factory=list)   # intervals charged for the reserve
    reserve_until: Optional[datetime] = None
    holds: list[PriceSlot] = field(default_factory=list)          # intervals in which the battery holds
    current_hold: Optional[tuple[datetime, datetime]] = None
    next_hold: Optional[tuple[datetime, datetime]] = None
    block_kind: Optional[str] = None     # "price" or "reserve" for the running charging block
    priced_slots: list[PriceSlot] = field(default_factory=list)   # chosen because they pay off
    at_target: bool = False              # the state of charge has reached the target
    slot_kw: dict = field(default_factory=dict)   # start → planned grid charging power in kW
    current_kw: Optional[float] = None   # power of the running charging block
    next_kw: Optional[float] = None      # power of the next charging block

    @property
    def charging_now(self) -> bool:
        """True while the current time lies inside a planned charging block."""
        return self.current_block is not None


def quantile(values: list[float], q: float) -> float:
    """Linear-interpolated quantile ``q`` (0…1) of ``values``.

    Raises:
        ValueError: ``values`` is empty.
    """
    # Sort a copy; an empty list has no quantile.
    ordered = sorted(values)
    if not ordered:
        raise ValueError("empty")
    # Position between two neighbours, then interpolate linearly.
    pos = (len(ordered) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def merge_blocks(slots: Iterable[PriceSlot]) -> list[tuple[datetime, datetime]]:
    """Join adjacent intervals into continuous (start, end) blocks."""
    blocks: list[list[datetime]] = []
    for slot in sorted(slots, key=lambda x: x.start):
        # Extend the previous block if this interval starts where it ends.
        if blocks and blocks[-1][1] == slot.start:
            blocks[-1][1] = slot.end
        else:
            blocks.append([slot.start, slot.end])
    return [(a, b) for a, b in blocks]


# Power shaping: prices within this band count as equal; power is rounded up to this step.
SHAPE_PRICE_BAND = 0.5      # ct/kWh
SHAPE_KW_STEP = 0.5         # kW


def shape_power(energy: dict[PriceSlot, float], max_kw: float, min_kw: float, now: datetime,
                shaping: bool = True, pool: Optional[Iterable[PriceSlot]] = None,
                fixed: Optional[Iterable[PriceSlot]] = None) -> tuple[dict[datetime, float], dict[datetime, float]]:
    """Charging power per interval (kW) for the grid energy the plan puts into each interval.

    Energy is only moved inside a block of neighbouring intervals, so the state of charge at
    the end of every block stays as planned (inside a block the house runs on the grid).
    Inside a block the cheapest intervals get full power; the energy left for the next
    price level (prices within ``SHAPE_PRICE_BAND``) is spread evenly over its intervals,
    later ones first, and never below ``min_kw`` (below that the inverter works poorly).
    Lower power means lower current: less heat and fewer losses in battery and inverter.
    Intervals that get no energy drop out (0 kW). Without ``shaping`` every chosen interval
    runs at ``max_kw`` as before.

    ``pool``: further intervals that may be charged (they pass their own threshold). A block
    grows into neighbouring pool intervals that cost at most as much as its dearest chosen
    interval (plus the band), so the same energy can be spread wider at the same price.

    ``fixed``: intervals whose block keeps full power and does not grow (reserve charging has a
    deadline and stops at the reserve: its energy must not move later or get less power).
    The running interval stays first in its price level, so a block that has started is not
    dropped when the real state of charge runs ahead of the plan.

    Returns (kW per interval start, grid energy per interval start); the energy of each block
    is kept exactly (rounding only raises the power, not the planned energy).
    """
    out: dict[datetime, float] = {}
    got: dict[datetime, float] = {}
    if not energy:
        return out, got
    if not shaping or max_kw <= 0:
        return ({slot.start: round(max_kw, 2) for slot, e in energy.items() if e > 1e-6},
                {slot.start: e for slot, e in energy.items() if e > 1e-6})
    fixed_starts = {x.start for x in (fixed or [])}
    min_kw = max(0.0, min(min_kw, max_kw))

    def hours(slot: PriceSlot) -> float:
        return max(0.0, (slot.end - max(slot.start, now)).total_seconds() / 3600.0)

    def up(kw: float) -> float:
        """Round up to the power step, within min and max."""
        step = SHAPE_KW_STEP
        return round(min(max_kw, max(min_kw, -(-kw // step) * step if kw > 0 else 0.0)), 2)

    chosen = sorted((x for x, e in energy.items() if e > 1e-6), key=lambda x: x.start)
    by_start = {x.start: x for x in (pool or [])}
    by_end = {x.end: x for x in (pool or [])}
    taken = {x.start for x in chosen}
    for a, b in merge_blocks(chosen):
        block = [x for x in chosen if a <= x.start < b and hours(x) > 0]
        left = sum(energy[x] for x in block)
        if not block:
            continue
        if any(x.start in fixed_starts for x in block):
            # Reserve in this block: full power as planned, no growth.
            for x in block:
                out[x.start] = round(max_kw, 2)
                got[x.start] = energy[x]
            continue
        # Grow into neighbouring pool intervals at (about) the same price.
        top = max(x.price for x in block) + SHAPE_PRICE_BAND
        nxt = by_start.get(b)
        while nxt is not None and nxt.start not in taken and nxt.price <= top and hours(nxt) > 0:
            block.append(nxt)
            taken.add(nxt.start)
            nxt = by_start.get(nxt.end)
        prv = by_end.get(a)
        while prv is not None and prv.start not in taken and prv.price <= top and hours(prv) > 0:
            block.append(prv)
            taken.add(prv.start)
            prv = by_end.get(prv.start)
        # Cheapest first; with equal prices the running interval first (no flapping), then the
        # later interval first (less time at a high charge).
        order = sorted(block, key=lambda x: (x.price, 0 if x.start <= now < x.end else 1, -x.start.timestamp()))
        i = 0
        while i < len(order) and left > 1e-6:
            level = [order[i]]
            while i + len(level) < len(order) and order[i + len(level)].price <= order[i].price + SHAPE_PRICE_BAND:
                level.append(order[i + len(level)])
            i += len(level)
            cap = sum(max_kw * hours(x) for x in level)
            if left >= cap - 1e-6:
                for x in level:
                    out[x.start] = round(max_kw, 2)
                    got[x.start] = max_kw * hours(x)
                left -= cap
                continue
            # Spread the rest: as many intervals as possible (latest first) at ≥ min power.
            use = list(level)
            while len(use) > 1 and left / sum(hours(x) for x in use) < min_kw:
                use.pop()           # drop the earliest of the level (order is latest first)
            span = sum(hours(x) for x in use)
            kw = up(left / span)
            for x in use:
                out[x.start] = kw
                got[x.start] = left * hours(x) / span
            left = 0.0
    return out, got


def _shaped(chosen: list[PriceSlot], kw: dict[datetime, float], pool: Iterable[PriceSlot]) -> list[PriceSlot]:
    """The intervals that charge after shaping (chosen or grown into), in time order."""
    byk = {x.start: x for x in list(pool) + list(chosen)}
    return sorted((byk[t] for t, v in kw.items() if v > 0 and t in byk), key=lambda x: x.start)


def merge_blocks_kw(slots: Iterable[PriceSlot], kw: dict[datetime, float]) -> list[tuple[datetime, datetime, float]]:
    """Join adjacent intervals with the same power into (start, end, kW) blocks."""
    blocks: list[list] = []
    for slot in sorted(slots, key=lambda x: x.start):
        p = kw.get(slot.start)
        if blocks and blocks[-1][1] == slot.start and blocks[-1][2] == p:
            blocks[-1][1] = slot.end
        else:
            blocks.append([slot.start, slot.end, p])
    return [(a, b, p) for a, b, p in blocks]


def slots_from_entries(entries: list[dict[str, Any]], offset_ct: float = 0.0,
                       parse=datetime.fromisoformat) -> list[PriceSlot]:
    """Turn a price list (start_time, price in €/kWh) into intervals in ct/kWh.

    The interval length follows from the distance of the start times (hour or
    quarter hour); the last interval inherits the length of the previous one.
    """
    # Parse every entry; entries without a valid time or price are skipped.
    rows = []
    for entry in entries:
        try:
            rows.append((parse(str(entry["start_time"])), float(entry["price"])))
        except (KeyError, TypeError, ValueError):
            continue
    rows.sort(key=lambda row: row[0])
    # Build the intervals; the step length is taken from the next start time.
    out: list[PriceSlot] = []
    step = timedelta(hours=1)
    for i, (start, price) in enumerate(rows):
        if i + 1 < len(rows):
            gap = rows[i + 1][0] - start
            if timedelta(0) < gap <= timedelta(hours=1):
                step = gap
        # €/kWh → ct/kWh, plus the optional surcharge.
        out.append(PriceSlot(start, start + step, round(price * 100 + offset_ct, 3)))
    return out


def _slot_hours(slot: PriceSlot, now: datetime) -> float:
    """Remaining length of ``slot`` from ``now`` in hours."""
    return max(0.0, (slot.end - max(slot.start, now)).total_seconds() / 3600.0)


def plan(inp: PlanInput) -> PlanResult:
    """Decide which intervals to charge in; see the module docstring."""
    now, lang = inp.now, inp.lang
    # Intervals that still have at least MIN_SLOT_REST left, and the running one.
    future = [s for s in inp.slots if s.end - max(s.start, now) >= MIN_SLOT_REST]
    known_end = max((s.end for s in future), default=None)
    est = [s for s in inp.est_slots if known_end is not None and s.start >= known_end]
    current = next((s for s in inp.slots if s.contains(now)), None)
    res = PlanResult(status="off", message="", current_price=current.price if current else None)

    extra: list = []   # notes appended to every message (e.g. predictive mode without profile)

    def say(*parts) -> PlanResult:
        """Set the message parts and their text, return the result."""
        parts = (*parts, *extra)
        res.parts = list(parts)
        res.message = render(lang, *parts)
        return res

    # Mode off: nothing to plan.
    if inp.mode not in MODES or inp.mode == "off":
        return say(msg("gc_off"))
    # Without prices or battery data no plan is possible.
    if not future:
        res.status = "no_prices"
        return say(msg("gc_no_prices"))
    if inp.soc is None or not inp.capacity_kwh:
        res.status = "no_data"
        return say(msg("gc_no_data"))

    # Target state of charge, lowered by the credited PV forecast.
    target = float(inp.target_soc)
    # The PV credit lowers the target in target charging only; the forecast contains PV itself.
    if inp.pv_forecast_kwh and inp.pv_credit > 0 and not (inp.predictive and inp.profile is not None):
        target -= inp.pv_forecast_kwh * inp.pv_credit / 100.0 / inp.capacity_kwh * 100.0
    target = round(max(inp.floor_soc, min(100.0, target)), 1)
    res.target_eff = target

    # Energy to draw from the grid: the charging path loses √efficiency.
    eta_charge = math.sqrt(max(0.5, min(1.0, inp.efficiency)))
    # Reserve charging comes first: it does not depend on the price.
    reserve = select_reserve(inp, future, eta_charge)
    if reserve is not None:
        res.reserve_slots, res.reserve_need_kwh, res.reserve_until = reserve
        if res.reserve_need_kwh > FULL_EPSILON_KWH:
            until = f"{res.reserve_until:%H:%M}"
            if res.reserve_slots:
                extra += [" ", msg("gc_reserve", soc=fnum(inp.reserve_soc, 0),
                                   kwh=fnum(res.reserve_need_kwh, 1), until=until)]
            else:
                extra += [" ", msg("gc_reserve_wait", soc=fnum(inp.reserve_soc, 0),
                                   kwh=fnum(res.reserve_need_kwh, 1), until=until,
                                   limit=fnum(inp.reserve_max_price, 1))]

    # Energy missing in the battery; nothing to do if it is (almost) full.
    need = max(0.0, (target - inp.soc) / 100.0 * inp.capacity_kwh)
    res.need_kwh = round(need, 2)
    res.at_target = need <= FULL_EPSILON_KWH
    if need <= FULL_EPSILON_KWH and not res.reserve_slots and not (inp.predictive and inp.hold):
        res.status = "full"
        return say(msg("gc_full", target=fnum(target, 0)))
    grid_needed = need / eta_charge

    # Threshold and the explanation text for the chosen mode.
    if inp.mode == "limit":
        threshold = float(inp.price_limit)
        why = msg("gc_why_limit", limit=fnum(threshold, 1))
    else:
        ref = quantile([s.price for s in future] + [s.price for s in est], 0.75)
        res.reference_price = round(ref, 2)
        threshold = ref * inp.efficiency - inp.min_spread
        why = msg("gc_why_auto", spread=fnum(inp.min_spread, 1), ref=fnum(ref, 1))
    res.threshold = round(threshold, 2)

    # Candidate intervals.
    per_slot: dict[datetime, float] = {}
    if inp.mode == "limit":
        ok = [s for s in future if s.price <= threshold]
        per_slot = {s.start: threshold for s in future}
    else:
        # Charging only pays off against the hours that come *after* the
        # interval (those are the hours the stored energy replaces).
        ok = []
        for slot in future:
            later = [x.price for x in future if x.start > slot.start] + [x.price for x in est]
            if len(later) < 4:
                continue
            thr = quantile(later, 0.75) * inp.efficiency - inp.min_spread
            per_slot[slot.start] = thr
            if slot.price <= thr:
                ok.append(slot)
    res.slot_thresholds = {k: round(v, 2) for k, v in per_slot.items()}
    # The "pays off up to" line for the chart, continued over the estimated hours (display only –
    # charging still happens only at known prices). If the estimate does not count in the plan, the
    # line is also drawn over the known intervals as it would be with the estimate (show_thresholds).
    shown = est or [s for s in inp.show_est_slots if known_end is not None and s.start >= known_end]
    if inp.mode != "limit" and shown:
        ests = sorted(shown, key=lambda x: x.start)
        thr_of = lambda later: round(quantile(later, 0.75) * inp.efficiency - inp.min_spread, 2)  # noqa: E731
        for i, slot in enumerate(ests):
            later = [x.price for x in ests[i + 1:]]
            if len(later) >= 4:
                res.est_thresholds[slot.start] = thr_of(later)
        if not est:
            extra_later = [x.price for x in ests]
            for slot in future:
                later = [x.price for x in future if x.start > slot.start] + extra_later
                if len(later) >= 4:
                    res.show_thresholds[slot.start] = thr_of(later)
    # Cheapest first; ties go to the earlier interval.
    candidates = sorted(ok, key=lambda s: (s.price, s.start))

    if est:
        extra += [" ", msg("gc_est_used", at=f"{known_end:%H:%M}")]
    # Predictive charging: the forecast decides how much and where.
    if inp.predictive and inp.profile is not None:
        return _plan_predictive(inp, res, future, candidates, why, eta_charge, say)
    if inp.predictive:
        extra += [" ", msg("gc_pred_no_profile")]

    if not candidates and not res.reserve_slots:
        res.status = "waiting"
        if need <= FULL_EPSILON_KWH:
            res.status = "full"
            return say(msg("gc_full", target=fnum(target, 0)))
        return say(msg("gc_waiting", why=why))

    # Take intervals until the needed grid energy is covered.
    chosen: list[PriceSlot] = []
    per_energy: dict[PriceSlot, float] = {}
    energy = cost = 0.0
    for slot in candidates:
        if energy >= grid_needed - 1e-9:
            break
        part = min(inp.charge_kw * _slot_hours(slot, now), grid_needed - energy)
        chosen.append(slot)
        per_energy[slot] = part
        energy += part
        cost += part * slot.price / 100.0
    energy_price = energy
    priced = list(chosen)
    # Reserve intervals not chosen for price: their energy up to the reserve.
    r_left = res.reserve_need_kwh / eta_charge
    for slot in sorted(res.reserve_slots, key=lambda s: (s.price, s.start)):
        if slot in chosen or r_left <= 1e-9:
            continue
        part = min(inp.charge_kw * _slot_hours(slot, now), r_left)
        chosen.append(slot)
        per_energy[slot] = part
        r_left -= part
        energy += part
        cost += part * slot.price / 100.0

    # Power per interval (shaping moves energy only inside a block); unused intervals drop out.
    res.slot_kw, got = shape_power(per_energy, inp.charge_kw, inp.min_charge_kw, now, inp.shape_power,
                                   pool=candidates, fixed=res.reserve_slots)
    chosen = _shaped(chosen, res.slot_kw, candidates + list(res.reserve_slots))
    priced = [x for x in chosen if x in priced or (x in candidates and x not in res.reserve_slots)]
    # Cost with the energy per interval after shaping (the same energy per block).
    cost = sum(got.get(x.start, 0.0) * x.price / 100.0 for x in chosen)
    # Results in time order.
    res.selected = sorted(chosen, key=lambda s: s.start)
    if inp.mode == "auto" and priced:
        # Shown threshold = the highest threshold among the intervals chosen for price.
        res.threshold = round(max(per_slot[s.start] for s in priced), 2)
    res.grid_kwh = round(energy, 2)
    res.est_cost_eur = round(cost, 2)
    res.avg_price = round(cost / energy * 100.0, 2) if energy > 0 else None

    # Find the running block and the next one.
    res.priced_slots = priced
    _blocks(res, now)
    if res.reserve_slots and not priced:
        why = msg("gc_why_reserve", soc=fnum(inp.reserve_soc, 0), until=f"{res.reserve_until:%H:%M}")

    # Status and message; add a note if the cheap intervals are not enough.
    short = need > FULL_EPSILON_KWH and energy_price < grid_needed - 0.05
    if res.current_block:
        res.status = "charging"
        head = msg("gc_charging", end=f"{res.current_block[1]:%H:%M}", why=why)
    else:
        res.status = "planned"
        a, b = res.next_block
        head = msg("gc_planned", start=f"{a:%H:%M}", end=f"{b:%H:%M}", why=why)
    tail = msg("gc_short", energy=fnum(energy_price, 1), needed=fnum(grid_needed, 1)) if short and priced else None
    return say(head, tail)


def _blocks(res: PlanResult, now: datetime) -> None:
    """Set the running and the next charging and holding blocks.

    A running charging block counts as "reserve" if all its intervals were chosen
    for the reserve only; the controller then stops it once the reserve is reached.
    """
    reserve_only = set(res.reserve_slots) - set(res.priced_slots)
    # A change of power starts a new block (the inverter window has one power).
    for a, b, kw in merge_blocks_kw(res.selected, res.slot_kw):
        if a <= now < b and res.current_block is None:
            res.current_block = (a, b)
            res.current_kw = kw
            inside = [s for s in res.selected if a <= s.start < b]
            res.block_kind = "reserve" if inside and all(s in reserve_only for s in inside) else "price"
        elif a > now and res.next_block is None:
            res.next_block = (a, b)
            res.next_kw = kw
    for a, b in merge_blocks(res.holds):
        if a <= now < b and res.current_hold is None:
            res.current_hold = (a, b)
        elif a > now and res.next_hold is None:
            res.next_hold = (a, b)


def select_reserve(inp: PlanInput, future: list[PriceSlot], eta_charge: float
                   ) -> Optional[tuple[list[PriceSlot], float, datetime]]:
    """Intervals that fill the reserve: the cheapest known ones up to the deadline.

    Returns:
        (intervals, missing battery energy in kWh, deadline), or None if reserve
        charging is off. The price only decides the order, not whether to charge
        (except the optional cap). A deadline in the past or very near is widened
        to the next two hours so the reserve is still filled soon.
    """
    if inp.reserve_soc is None or inp.soc is None or not inp.capacity_kwh:
        return None
    now = inp.now
    need = max(0.0, (float(inp.reserve_soc) - float(inp.soc)) / 100.0 * float(inp.capacity_kwh))
    until = max(inp.reserve_deadline or now + RESERVE_DEFAULT, now + RESERVE_MIN)
    # Hysteresis: a small drift below a reached reserve is not charged again at once.
    small = RESERVE_REENGAGE_SOC / 100.0 * float(inp.capacity_kwh)
    if need <= FULL_EPSILON_KWH or (not inp.reserve_active and need < small):
        return [], 0.0, until
    pool = [s for s in future if s.start < until
            and (inp.reserve_max_price <= 0 or s.price <= inp.reserve_max_price)]
    grid = need / eta_charge
    picked: list[PriceSlot] = []
    got = 0.0
    for slot in sorted(pool, key=lambda s: (s.price, s.start)):
        if got >= grid - 1e-9:
            break
        picked.append(slot)
        got += inp.charge_kw * _slot_hours(slot, now)
    return sorted(picked, key=lambda s: s.start), round(need, 2), until


def _plan_predictive(inp: PlanInput, res: PlanResult, future: list[PriceSlot], candidates: list[PriceSlot],
                     why: Any, eta_charge: float, say: Any) -> PlanResult:
    """Predictive branch of ``plan``: forecast the state of charge and charge where it pays off.

    The target state of charge stays the upper limit; the PV credit is not
    needed because the forecast contains PV.
    """
    now = inp.now
    res.predictive = True
    prices = sorted(future, key=lambda s: s.start)
    # The forecast looks at least 36 h ahead (PV of the next day), also before tomorrow's prices are known;
    # grid charging is still planned only in intervals with a known price.
    sim = SimInput(now=now, end=max(prices[-1].end, now + SIM_MIN_HORIZON), soc=float(inp.soc), capacity_kwh=float(inp.capacity_kwh),
                   floor_soc=float(inp.discharge_floor), target_soc=float(inp.target_soc), profile=inp.profile,
                   efficiency=inp.efficiency, margin=inp.margin, absent=inp.absent, pv_at=inp.pv_at,
                   load_at=inp.load_at)

    est = [s for s in inp.est_slots if s.start >= prices[-1].end]

    def price_at(t: datetime) -> Optional[float]:
        """Grid price at a moment: known, else the cautious estimate (R05), else None."""
        for slot in prices:
            if slot.start <= t < slot.end:
                return slot.price
        for slot in est:
            if slot.start <= t < slot.end:
                return slot.price
        return None

    # In mode "limit" the user's limit decides; the later price only has to cover the losses.
    spread = inp.min_spread if inp.mode == "auto" else 0.0
    # Reserve intervals charge anyway and stop at the reserve.
    fixed = {slot: float(inp.reserve_soc) for slot in res.reserve_slots}
    # Holding can pay where the price is clearly below the dear later hours (no conversion
    # loss: the energy is already stored). The simulation decides.
    pool: list[PriceSlot] = []
    if inp.hold:
        for i, slot in enumerate(prices):
            later = [x.price for x in prices[i + 1:]]
            if len(later) >= 4 and slot.price <= quantile(later, 0.75) - spread:
                pool.append(slot)
    charges, base, after, held = select_predictive(sim, candidates, price_at, inp.charge_kw, spread,
                                                   lambda slot: _slot_hours(slot, now), fixed=fixed,
                                                   hold_slots=pool)
    res.soc_forecast_base = list(zip(base.times, base.soc))
    res.soc_forecast = list(zip(after.times, after.soc))
    res.empty_at = base.first_empty
    res.shortfall_kwh = round(sum(base.unserved), 2)
    res.shortfall_after_kwh = round(sum(after.unserved), 2)
    res.spill_after_kwh = round(sum(after.spilled), 2)
    res.target_eff = float(inp.target_soc)
    # Battery-side energy per interval → grid energy and cost.
    chosen, energy, cost = [], 0.0, 0.0
    per_energy: dict[PriceSlot, float] = {}
    for slot in prices:
        kwh = sum(v for t, v in charges.items() if slot.start <= t < slot.end)
        if kwh > 1e-6:
            per_energy[slot] = kwh / eta_charge
    # Power per interval: energy moves only inside a block, so the forecast's state of charge at the
    # end of every block is unchanged (inside a block the house runs on the grid).
    # Pool for growing a block: candidates that are not held (holding and charging exclude each other).
    pool = [x for x in candidates if not any(x.start <= t < x.end for t in held)]
    res.slot_kw, got = shape_power(per_energy, inp.charge_kw, inp.min_charge_kw, now, inp.shape_power,
                                   pool=pool, fixed=res.reserve_slots)
    chosen = _shaped(list(per_energy), res.slot_kw, pool + list(res.reserve_slots))
    # Grid energy and cost with the energy per interval after shaping (the same energy per block).
    for x in chosen:
        part = got.get(x.start, 0.0)
        energy += part
        cost += part * x.price / 100.0
    res.need_kwh = round(sum(charges.values()), 2)
    res.selected = chosen
    # Chosen for price: intervals that pass their own threshold (a reserve interval may too).
    cand = set(candidates)
    res.priced_slots = [x for x in chosen if x in cand or x not in res.reserve_slots]
    res.holds = [x for x in prices if any(x.start <= t < x.end for t in held)]
    res.grid_kwh = round(energy, 2)
    res.est_cost_eur = round(cost, 2)
    res.avg_price = round(cost / energy * 100.0, 2) if energy > 0 else None
    if res.priced_slots and inp.mode == "auto":
        res.threshold = round(max(res.slot_thresholds.get(s.start, 0.0) for s in res.priced_slots), 2)
    _blocks(res, now)
    if res.reserve_slots and not res.priced_slots:
        why = msg("gc_why_reserve", soc=fnum(inp.reserve_soc, 0), until=f"{res.reserve_until:%H:%M}")
    empty = f"{base.first_empty:%H:%M}" if base.first_empty else None
    # Holding: running now (and no charging), or the next one as a note.
    hold_note: list = []
    if res.current_hold and not res.current_block:
        res.status = "holding"
        a, b = res.current_hold
        return say(msg("gc_hold", end=f"{b:%H:%M}"))
    if res.next_hold:
        a, b = res.next_hold
        hold_note = [" ", msg("gc_hold_next", start=f"{a:%H:%M}", end=f"{b:%H:%M}")]
    if not chosen and res.at_target and not res.holds:
        # Target reached and nothing to hold: the same "full" as without forecast (ends a window).
        res.status = "full"
        return say(msg("gc_full", target=fnum(inp.target_soc, 0)))
    if not chosen:
        if base.first_empty is None:
            # The battery lasts until the end of the known prices.
            res.status = "enough"
            low_at = f"{base.min_at:%H:%M}" if base.min_at else "–"
            return say(msg("gc_pred_enough", soc=fnum(base.min_soc or 0, 0), at=low_at), *hold_note)
        res.status = "waiting"
        return say(msg("gc_waiting", why=why), " ",
                   msg("gc_pred_empty", at=empty, kwh=fnum(res.shortfall_kwh, 1)), *hold_note)
    if res.current_block:
        res.status = "charging"
        head = msg("gc_charging", end=f"{res.current_block[1]:%H:%M}", why=why)
    else:
        res.status = "planned"
        a, b = res.next_block
        head = msg("gc_planned", start=f"{a:%H:%M}", end=f"{b:%H:%M}", why=why)
    note = msg("gc_pred_note", at=empty, kwh=fnum(res.shortfall_kwh, 1)) if empty else msg("gc_pred_keep")
    return say(head, " ", note, *hold_note)


def write_window(block: tuple[datetime, datetime], now: datetime) -> tuple[str, str]:
    """Charge window for the inverter as (hh:mm, hh:mm) within today.

    The inverter only knows times of day; a block across midnight is written
    up to 23:59 and set again after midnight.
    """
    # Clip the block to today.
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    start = max(block[0], day_start)
    end = min(block[1], day_end)
    # 24:00 is not a valid inverter time; use 23:59 instead.
    end_text = "23:59" if end >= day_end else f"{end:%H:%M}"
    return f"{start:%H:%M}", end_text


def auto_target(kw: dict[str, Any], step: float = 5.0, tol_kwh: float = 0.05) -> float:
    """Lowest target state of charge (in ``step`` %) that covers the forecast as well as the maximum."""
    return auto_target_why(kw, step, tol_kwh)[0]


def auto_target_why(kw: dict[str, Any], step: float = 5.0, tol_kwh: float = 0.05,
                    feedin_price: Optional[float] = None) -> tuple[float, dict[str, Any]]:
    """Automatic target plus the numbers that explain it (for the activity log).

    The set target is the maximum. Charging above the lowest target that covers the forecast as well as
    the maximum only adds grid energy that the forecast does not need (PV refills the battery, or no
    cheaper window follows). The search starts at the discharge floor + one step and never below the
    current state of charge (a target below it plans no charging and says nothing about coverage).
    Binary search, a few plan runs.

    Returns:
        (target, why). ``why["case"]``: "soc" (the state of charge is already at the maximum),
        "covered" (no grid energy at expensive times is left), "partial" (charging more would not lower
        what is left) or "max" (only the maximum covers the forecast). Further keys: max, short (kWh from
        the grid at expensive times with the target), short_max, below (next lower step), short_below, pv_kwh.
        With ``feedin_price`` (ct/kWh) > 0 the cheapest step is chosen instead (case "cost", see
        ``_cheapest_target``).
    """
    hi = float(kw["target_soc"])
    floor = float(kw.get("discharge_floor", 10.0))
    soc = kw.get("soc")
    pv = kw.get("pv_forecast_kwh")
    # Strictly above the current state of charge: at or below it the plan charges nothing.
    lo = max(10.0, math.ceil((floor + step) / step) * step,
             (math.floor(float(soc) / step) + 1) * step if soc is not None else 0.0)
    if lo >= hi:
        return hi, {"case": "soc", "max": hi}
    steps = [lo + i * step for i in range(int((hi - lo) // step) + 1)]
    if steps[-1] < hi:
        steps.append(hi)
    cache: dict[float, PlanResult] = {}

    def run(t: float) -> PlanResult:
        if t not in cache:
            cache[t] = plan(PlanInput(**{**kw, "target_soc": t}))
        return cache[t]

    def short(t: float) -> float:
        r = run(t)
        return r.shortfall_after_kwh if r.shortfall_after_kwh is not None else r.shortfall_kwh

    # Cost criterion when a feed-in tariff is set: the cheapest step, not only the lowest that covers.
    if feedin_price is not None and feedin_price > 0:
        return _cheapest_target(steps, run, short, float(feedin_price), hi, pv)

    s_max = short(hi)
    best = s_max + tol_kwh              # coverage of the maximum
    a, b = 0, len(steps) - 1            # steps[b] is known to reach it
    while a < b:
        m = (a + b) // 2
        if short(steps[m]) <= best:
            b = m
        else:
            a = m + 1
    target = steps[b]
    why: dict[str, Any] = {"max": hi, "short": round(short(target), 2), "short_max": round(s_max, 2),
                           "pv_kwh": round(float(pv), 1) if isinstance(pv, (int, float)) else None}
    if b > 0:
        why["below"] = steps[b - 1]
        why["short_below"] = round(short(steps[b - 1]), 2)
    if target >= hi:
        why["case"] = "max"
    elif short(target) <= tol_kwh:
        why["case"] = "covered"
    else:
        why["case"] = "partial"
    return target, why


def _cost_eur(r: PlanResult, short_kwh: float, feedin_ct: float) -> Optional[float]:
    """Cost of a plan in €: grid charging + later grid energy at the dear price − feed-in of spilled PV."""
    dear = r.reference_price if r.reference_price is not None else r.avg_price
    if dear is None:
        return None
    return r.est_cost_eur + short_kwh * dear / 100.0 - (r.spill_after_kwh or 0.0) * feedin_ct / 100.0


def _cheapest_target(steps: list[float], run, short, feedin_ct: float, hi: float, pv) -> tuple[float, dict[str, Any]]:
    """Cost criterion: of all steps the one with the lowest cost (ties: the lower target).

    Charging more from the grid lowers the later grid energy at dear prices but can push PV out of
    the battery, which is then fed in at the (low) feed-in tariff. Each step is one plan run.
    """
    costs = {}
    for t in steps:
        c = _cost_eur(run(t), short(t), feedin_ct)
        if c is not None:
            costs[t] = c
    if not costs:
        return hi, {"case": "max", "max": hi}
    best = min(costs.values())
    target = min(t for t, c in costs.items() if c <= best + 0.005)
    r, r_max = run(target), run(hi)
    why = {"case": "cost", "max": hi, "feedin_ct": feedin_ct, "cost_eur": round(costs[target], 2),
           "cost_max_eur": round(costs.get(hi, costs[target]), 2), "short": round(short(target), 2),
           "short_max": round(short(hi), 2), "spill_kwh": round(r.spill_after_kwh or 0.0, 2),
           "spill_max_kwh": round(r_max.spill_after_kwh or 0.0, 2), "grid_kwh": round(r.grid_kwh, 2),
           "pv_kwh": round(float(pv), 1) if isinstance(pv, (int, float)) else None}
    i = steps.index(target)
    if i > 0 and steps[i - 1] in costs:
        why["below"] = steps[i - 1]
        why["cost_below_eur"] = round(costs[steps[i - 1]], 2)
    return target, why


def target_why_parts(why: dict[str, Any]) -> list:
    """Language-neutral reason of the automatic target for the activity log (i18n parts)."""
    try:
        from .i18n import fnum, msg
    except ImportError:          # loaded outside the package (tests)
        from i18n import fnum, msg

    case = why.get("case")
    if case == "soc":
        return [msg("at_why_soc", max=fnum(why.get("max"), 0))]
    if case == "cost":
        parts = [msg("at_why_cost", c=fnum(why.get("cost_eur"), 2), fi=fnum(why.get("feedin_ct"), 1))]
        if why.get("cost_max_eur") is not None and why["cost_max_eur"] - why["cost_eur"] > 0.005:
            parts.append(msg("at_why_cost_max", max=fnum(why.get("max"), 0), cm=fnum(why["cost_max_eur"], 2),
                             sp=fnum(why.get("spill_max_kwh"), 1)))
        if why.get("cost_below_eur") is not None and why["cost_below_eur"] - why["cost_eur"] > 0.005:
            parts.append(msg("at_why_cost_below", b=fnum(why["below"], 0), cb=fnum(why["cost_below_eur"], 2)))
        return parts
    if case == "covered":
        parts = [msg("at_why_covered_pv", pv=fnum(why["pv_kwh"], 1)) if why.get("pv_kwh") else msg("at_why_covered")]
    elif case == "partial":
        parts = [msg("at_why_partial", max=fnum(why.get("max"), 0), s=fnum(why.get("short_max"), 1))]
    else:
        parts = [msg("at_why_max")]
    if why.get("below") is not None and why.get("short_below") is not None:
        extra = why["short_below"] - (why.get("short") or 0.0)
        if extra > 0.05:
            parts.append(msg("at_why_lower", b=fnum(why["below"], 0), e=fnum(extra, 1)))
    return parts
