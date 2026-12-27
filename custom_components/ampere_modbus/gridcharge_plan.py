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
except ImportError:  # pragma: no cover - standalone use in tests
    from i18n import fnum, msg, render

# Valid planner modes.
MODES = ("off", "limit", "auto")
# A running interval is only used if at least 5 minutes of it remain.
MIN_SLOT_REST = timedelta(minutes=5)
# Below this missing energy (kWh) the battery counts as full.
FULL_EPSILON_KWH = 0.05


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


@dataclass
class PlanResult:
    """Outcome of one planning run."""

    status: str                      # off | no_prices | no_data | full | waiting | planned | charging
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
    current = next((s for s in inp.slots if s.contains(now)), None)
    res = PlanResult(status="off", message="", current_price=current.price if current else None)

    def say(*parts) -> PlanResult:
        """Set the message parts and their text, return the result."""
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
    if inp.pv_forecast_kwh and inp.pv_credit > 0:
        target -= inp.pv_forecast_kwh * inp.pv_credit / 100.0 / inp.capacity_kwh * 100.0
    target = round(max(inp.floor_soc, min(100.0, target)), 1)
    res.target_eff = target

    # Energy missing in the battery; nothing to do if it is (almost) full.
    need = max(0.0, (target - inp.soc) / 100.0 * inp.capacity_kwh)
    res.need_kwh = round(need, 2)
    if need <= FULL_EPSILON_KWH:
        res.status = "full"
        return say(msg("gc_full", target=fnum(target, 0)))

    # Energy to draw from the grid: the charging path loses √efficiency.
    eta_charge = math.sqrt(max(0.5, min(1.0, inp.efficiency)))
    grid_needed = need / eta_charge

    # Threshold and the explanation text for the chosen mode.
    if inp.mode == "limit":
        threshold = float(inp.price_limit)
        why = msg("gc_why_limit", limit=fnum(threshold, 1))
    else:
        ref = quantile([s.price for s in future], 0.75)
        res.reference_price = round(ref, 2)
        threshold = ref * inp.efficiency - inp.min_spread
        why = msg("gc_why_auto", spread=fnum(inp.min_spread, 1), ref=fnum(ref, 1))
    res.threshold = round(threshold, 2)

    # Candidate intervals.
    if inp.mode == "limit":
        ok = [s for s in future if s.price <= threshold]
    else:
        # Charging only pays off against the hours that come *after* the
        # interval (those are the hours the stored energy replaces).
        ok = []
        per_slot: dict[datetime, float] = {}
        for slot in future:
            later = [x.price for x in future if x.start > slot.start]
            if len(later) < 4:
                continue
            thr = quantile(later, 0.75) * inp.efficiency - inp.min_spread
            per_slot[slot.start] = thr
            if slot.price <= thr:
                ok.append(slot)
    # Cheapest first; ties go to the earlier interval.
    candidates = sorted(ok, key=lambda s: (s.price, s.start))
    if not candidates:
        res.status = "waiting"
        return say(msg("gc_waiting", why=why))

    # Take intervals until the needed grid energy is covered.
    chosen: list[PriceSlot] = []
    energy = cost = 0.0
    for slot in candidates:
        if energy >= grid_needed - 1e-9:
            break
        part = min(inp.charge_kw * _slot_hours(slot, now), grid_needed - energy)
        chosen.append(slot)
        energy += part
        cost += part * slot.price / 100.0

    # Results in time order.
    res.selected = sorted(chosen, key=lambda s: s.start)
    if inp.mode == "auto" and chosen:
        # Shown threshold = the highest threshold among the chosen intervals.
        res.threshold = round(max(per_slot[s.start] for s in chosen), 2)
    res.grid_kwh = round(energy, 2)
    res.est_cost_eur = round(cost, 2)
    res.avg_price = round(cost / energy * 100.0, 2) if energy > 0 else None

    # Find the running block and the next one.
    for a, b in merge_blocks(res.selected):
        if a <= now < b and res.current_block is None:
            res.current_block = (a, b)
        elif a > now and res.next_block is None:
            res.next_block = (a, b)

    # Status and message; add a note if the cheap intervals are not enough.
    short = energy < grid_needed - 0.05
    if res.current_block:
        res.status = "charging"
        head = msg("gc_charging", end=f"{res.current_block[1]:%H:%M}", why=why)
    else:
        res.status = "planned"
        a, b = res.next_block
        head = msg("gc_planned", start=f"{a:%H:%M}", end=f"{b:%H:%M}", why=why)
    tail = msg("gc_short", energy=fnum(energy, 1), needed=fnum(grid_needed, 1)) if short else None
    return say(head, tail)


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
