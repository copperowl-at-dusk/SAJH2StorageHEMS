"""Solar charge shifting (part 2b, pure logic).

Goal: on days with plenty of solar surplus the battery charges slowly in the
morning and takes the midday peak.  This lowers the feed-in peak into the grid
while the battery still gets full.  There is no hourly forecast: the decision
uses the learned daily balances, and protection rules run every minute.

Decision (once a day, as soon as PV produces):
- the day type of the recent days is "surplus", and
- the average solar surplus is at least 1.5 × the free battery capacity.

Full charging power is released by the first condition that applies:
- planned release time: middle of the learned PV window − 90 min + learned
  offset, limited to PV start + 1 h … min(latest release, PV end − 3 h)
- feed-in reaches the feed-in limit (default 60 % of PV nominal power)
- the battery falls behind: free capacity > remaining time until PV end − 1 h
  × half the maximum charging power
- grid charging runs
Once released, the day stays released (few register writes).

Learned offset (daily): if the battery was full more than 3 h before PV end on
a shifted day, release 30 min later; if it did not get full, 60 min earlier.
Limits ±180 min.

Release reasons are stored as codes (``time``, ``export`` …) so they stay
language-independent; ``i18n`` turns them into text.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Any, Optional

# Relative import inside the integration, direct import in standalone tests.
try:
    from .i18n import TEXTS, fnum, msg, render, t
except ImportError:  # pragma: no cover - standalone use in tests
    from i18n import TEXTS, fnum, msg, render, t

# Surplus must be this many times the free battery capacity to shift.
SURPLUS_FACTOR = 1.5
# Offset learning steps and limit in minutes.
OFFSET_LATER = 30
OFFSET_EARLIER = 60
OFFSET_LIMIT = 180
# Release this many watts before the feed-in limit is reached.
EXPORT_MARGIN_W = 300

# Release reason codes.
REASON_TIME = "time"
REASON_EXPORT = "export"
REASON_BEHIND = "behind"
REASON_GRID = "grid"


def reason_part(code: Optional[str]) -> Any:
    """Language-neutral reason: a message part for known codes, else the stored text."""
    if not code:
        return ""
    return msg(f"reason_{code}") if f"reason_{code}" in TEXTS else code


def reason_text(lang: str, code: Optional[str]) -> str:
    """Translated text for a release reason code (unknown codes are shown as they are)."""
    if not code:
        return ""
    text = t(lang, f"reason_{code}")
    return code if text == f"reason_{code}" else text


def _at(day: datetime, moment: time) -> datetime:
    """``day`` with the clock time replaced by ``moment``."""
    return day.replace(hour=moment.hour, minute=moment.minute, second=0, microsecond=0)


def _parse_hm(text: Optional[str]) -> Optional[time]:
    """Parse "HH:MM" into a time; None stays None."""
    if not text:
        return None
    hours, minutes = text.split(":")[:2]
    return time(int(hours), int(minutes))


def mean_time(values: list[Optional[str]]) -> Optional[time]:
    """Average of "HH:MM" strings (missing values are ignored)."""
    minutes = [int(v[:2]) * 60 + int(v[3:5]) for v in values if v]
    if not minutes:
        return None
    avg = round(sum(minutes) / len(minutes))
    return time(avg // 60, avg % 60)


@dataclass
class DayState:
    """What happened today; persisted so a restart keeps the decision."""

    day: str
    decided: bool = False
    shift: bool = False
    reason: Any = ""                      # decision as message part (text in old versions)
    release_at: Optional[str] = None      # planned release (ISO)
    released_at: Optional[str] = None     # actual release (ISO)
    release_reason: Optional[str] = None  # reason code
    offset_min: int = 0
    braked: bool = False                  # the brake was actually written
    skip: bool = False                    # limit was already lower – no brake today

    def as_dict(self) -> dict[str, Any]:
        """Plain dict for storage."""
        return dict(self.__dict__)


@dataclass
class ShiftInput:
    """Inputs for one step of the shifting logic."""

    now: datetime
    mode: str                              # off | auto
    balance: dict[str, Any]                # summary() of the daily balance
    pv_start: Optional[time]
    pv_end: Optional[time]
    soc: Optional[float]
    capacity_kwh: Optional[float]
    max_charge_kw: float
    pv_w: float = 0.0
    export_w: float = 0.0
    export_limit_w: float = 0.0
    latest_release: float = 14.0           # clock time in hours, e.g. 14.0
    offset_min: int = 0
    grid_charging: bool = False
    lang: str = "en"


@dataclass
class ShiftResult:
    """Result of one step."""

    status: str        # off | no_data | waiting_pv | not_today | braking | released | done
    message: str       # text in the language of ShiftInput.lang
    want_brake: bool = False
    release_at: Optional[datetime] = None
    window: Optional[tuple[datetime, datetime]] = None
    state: Optional[DayState] = None
    checks: dict[str, Any] = field(default_factory=dict)
    parts: list = field(default_factory=list)   # the message, language-neutral (i18n.msg parts)


def adapt_offset(offset: int, shifted_yesterday: bool, full_time: Optional[str],
                 pv_end: Optional[str]) -> tuple[int, str]:
    """New learned offset and a text key explaining the change."""
    # Days without shifting teach nothing.
    if not shifted_yesterday:
        return offset, "learn_no_shift"
    end = _parse_hm(pv_end)
    full = _parse_hm(full_time)
    # Not full by PV end: release earlier next time.
    if full is None:
        return max(-OFFSET_LIMIT, offset - OFFSET_EARLIER), "learn_earlier"
    # Full more than 3 h before PV end: release later next time.
    if end and (end.hour * 60 + end.minute) - (full.hour * 60 + full.minute) > 180:
        return min(OFFSET_LIMIT, offset + OFFSET_LATER), "learn_later"
    return offset, "learn_ok"


def step(inp: ShiftInput, state: Optional[DayState]) -> ShiftResult:
    """Run one minute of the shifting logic and return what to do."""
    now, lang = inp.now, inp.lang
    today = now.date().isoformat()

    def res(status: str, part: Any, **kw) -> ShiftResult:
        """Result with the message as text (input language) and as neutral part."""
        return ShiftResult(status, render(lang, part), parts=[part], **kw)
    # A new day starts with a fresh state.
    if state is None or state.day != today:
        state = DayState(day=today, offset_min=inp.offset_min)
    # Mode off or missing data: nothing to do.
    if inp.mode != "auto":
        return res("off", msg("sh_off"), state=state)
    if not inp.pv_start or not inp.pv_end or inp.soc is None or not inp.capacity_kwh:
        return res("no_data", msg("sh_no_data"), state=state)

    # Today's learned PV window.
    start, end = _at(now, inp.pv_start), _at(now, inp.pv_end)
    window = (start, end)
    if now >= end:
        return res("done", state.reason or msg("sh_done"), window=window, state=state)

    # Free battery capacity in kWh.
    room = max(0.0, (100.0 - inp.soc) / 100.0 * inp.capacity_kwh)

    # Decide once a day, as soon as PV produces.
    if not state.decided:
        if now < start and inp.pv_w < 100:
            return res("waiting_pv", msg("sh_waiting", start=f"{inp.pv_start:%H:%M}"), window=window, state=state)
        surplus = inp.balance.get("surplus_kwh") or 0.0
        day_type = inp.balance.get("type")
        state.decided = True
        if day_type != "surplus":
            # Only surplus days are shifted.
            state.reason = msg("sh_not_type", type=msg(f"type_{day_type or 'learning'}"))
        elif surplus < SURPLUS_FACTOR * room:
            # Not enough surplus to be sure the battery still gets full.
            state.reason = msg("sh_not_room", surplus=fnum(surplus, 1), room=fnum(room, 1))
        else:
            # Planned release: middle of the window − 90 min + learned offset, within bounds.
            mid = start + (end - start) / 2
            planned = mid - timedelta(minutes=90) + timedelta(minutes=state.offset_min)
            latest = now.replace(hour=int(inp.latest_release), minute=int(round((inp.latest_release % 1) * 60)),
                                 second=0, microsecond=0)
            lo, hi = start + timedelta(hours=1), min(latest, end - timedelta(hours=3))
            planned = max(lo, min(hi, planned)) if hi > lo else lo
            state.shift = True
            state.release_at = planned.isoformat()
            state.reason = msg("sh_active", time=f"{planned:%H:%M}")
        if not state.shift:
            return res("not_today", state.reason, window=window, state=state)

    # Not a shift day.
    if not state.shift:
        return res("not_today", state.reason, window=window, state=state)
    release_at = datetime.fromisoformat(state.release_at)
    # Already released today: stay released.
    if state.released_at:
        return res("released", msg("sh_released", time=f"{datetime.fromisoformat(state.released_at):%H:%M}",
                                   reason=reason_part(state.release_reason)),
                   release_at=release_at, window=window, state=state)

    # Protection rules.
    safe_end = end - timedelta(hours=1)
    hours_left = max(0.0, (safe_end - now).total_seconds() / 3600)
    capacity_left = hours_left * inp.max_charge_kw * 0.5
    checks = {"room_kwh": round(room, 2), "capacity_left_kwh": round(capacity_left, 2),
              "export_w": round(inp.export_w), "export_limit_w": round(inp.export_limit_w)}
    reason = None
    if now >= release_at:
        reason = REASON_TIME
    elif inp.export_limit_w and inp.export_w >= inp.export_limit_w - EXPORT_MARGIN_W:
        reason = REASON_EXPORT
    elif room > capacity_left:
        reason = REASON_BEHIND
    elif inp.grid_charging:
        reason = REASON_GRID
    if reason:
        # Release now and remember why.
        state.released_at = now.isoformat()
        state.release_reason = reason
        return res("released", msg("sh_released", time=f"{now:%H:%M}", reason=reason_part(reason)),
                   release_at=release_at, window=window, state=state, checks=checks)
    # Keep braking until the release time.
    return res("braking", msg("sh_braking", time=f"{release_at:%H:%M}"),
               want_brake=True, release_at=release_at, window=window, state=state, checks=checks)


def sanitize_store(data: dict[str, Any], today: datetime) -> tuple[dict[str, Any], list[str]]:
    """Check the stored learning state; returns the cleaned data and what was dropped.

    Invalid parts are reset instead of breaking the setup: an offset outside
    ±OFFSET_LIMIT, a day state from the future or with unknown fields, a saved
    charge limit that is no percentage, malformed history entries and pending
    days older than three days.
    """
    out = dict(data)
    dropped: list[str] = []
    # Learned offset: integer within the limits.
    try:
        offset = int(out.get("offset_min", 0))
        if abs(offset) > OFFSET_LIMIT:
            raise ValueError(offset)
        out["offset_min"] = offset
    except (TypeError, ValueError):
        out["offset_min"] = 0
        dropped.append("offset_min")
    # Today's state: must build a DayState and must not lie in the future.
    state = out.get("state")
    if state is not None:
        try:
            st = DayState(**state)
            if st.day > today.date().isoformat():
                raise ValueError(st.day)
        except (TypeError, ValueError):
            out["state"] = None
            dropped.append("state")
    # Saved charge power limit (restored after the brake): a percentage or nothing.
    limit = out.get("saved_limit")
    if limit is not None:
        try:
            if not 0 <= float(limit) <= 110:
                raise ValueError(limit)
        except (TypeError, ValueError):
            out["saved_limit"] = None
            dropped.append("saved_limit")
    # History and pending days: dicts with a valid day; pending at most three days old.
    def _day_ok(item: Any, max_age: Optional[int]) -> bool:
        """True if ``item`` has a readable day, at most ``max_age`` days old."""
        try:
            day = datetime.fromisoformat(str(item["day"])).date()
        except (KeyError, TypeError, ValueError):
            return False
        return max_age is None or 0 <= (today.date() - day).days <= max_age
    for key, max_age in (("history", None), ("pending", 3)):
        items = out.get(key) or []
        good = [x for x in items if isinstance(x, dict) and _day_ok(x, max_age)]
        if len(good) != len(items):
            dropped.append(key)
        out[key] = good
    return out, dropped
