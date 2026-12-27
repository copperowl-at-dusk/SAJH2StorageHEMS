"""Input of the outer control loop: PV forecast and dark-doldrums probability.

The outer control loop (an own forecast model) sends two time series for the
next two days in 15-minute resolution through the action
``ampere_modbus.set_forecast``:

    start:         start of the first interval (ISO 8601 with time zone)
    step_minutes:  interval length, default 15
    pv_kw:         mean PV power per interval in kW (>= 0)
    dunkelflaute:  probability of dark doldrums per interval, 0 … 1
    source:        name of the model (optional)

Both series are independent: an action with only ``pv_kw`` keeps the
dunkelflaute series unchanged and vice versa.  The data is kept in the
integration's storage (survives restarts) and is outdated after ``MAX_AGE``.
Errors carry a text key and parameters so Home Assistant can show them in the
user's language.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

# Relative import inside the integration, direct import in standalone tests.
try:
    from .i18n import t
except ImportError:  # pragma: no cover - standalone use in tests
    from i18n import t

MAX_VALUES = 2 * 24 * 4 + 8        # two days of 15 min plus a margin
MAX_AGE = timedelta(hours=36)      # older data is ignored
MAX_PV_KW = 1000.0                 # plausibility limit
# Accepted series and their value ranges.
SERIES = {"pv_kw": (0.0, MAX_PV_KW), "dunkelflaute": (0.0, 1.0)}


class ForecastError(ValueError):
    """Invalid forecast data; ``key`` and ``params`` select the translated text."""

    def __init__(self, text_key: str, **params: Any) -> None:
        """Keep the text key and its parameters; the English text is the message."""
        self.text_key, self.params = text_key, params
        super().__init__(t("en", text_key, **params))

    def text(self, lang: str) -> str:
        """The error in the given language."""
        return t(lang, self.text_key, **self.params)


@dataclass
class Series:
    """A time series with fixed step length."""

    start: datetime
    step: timedelta
    values: list[float]
    received: datetime
    source: Optional[str] = None

    @property
    def end(self) -> datetime:
        """End of the last interval."""
        return self.start + len(self.values) * self.step

    def fresh(self, now: datetime) -> bool:
        """Recent enough and not yet over."""
        return now - self.received <= MAX_AGE and self.end > now

    def at(self, moment: datetime) -> Optional[float]:
        """Value of the interval containing ``moment`` (None outside)."""
        i = int((moment - self.start) // self.step)
        return self.values[i] if 0 <= i < len(self.values) else None

    def integral_h(self, a: datetime, b: datetime) -> float:
        """Sum of value × hours between a and b (partial intervals count pro rata)."""
        total = 0.0
        for i, v in enumerate(self.values):
            s = self.start + i * self.step
            # Overlap of interval i with [a, b) in seconds.
            overlap = (min(s + self.step, b) - max(s, a)).total_seconds()
            if overlap > 0:
                total += v * overlap / 3600.0
        return total

    def max_between(self, a: datetime, b: datetime) -> Optional[float]:
        """Highest value of the intervals touching [a, b)."""
        vals = [v for i, v in enumerate(self.values)
                if self.start + (i + 1) * self.step > a and self.start + i * self.step < b]
        return max(vals) if vals else None

    def points(self, now: datetime) -> list[list[Any]]:
        """[[start, value], …] from the running interval on."""
        return [[(self.start + i * self.step).isoformat(), v] for i, v in enumerate(self.values)
                if self.start + (i + 1) * self.step > now]

    def to_store(self) -> dict[str, Any]:
        """Plain dict for storage."""
        return {"start": self.start.isoformat(), "step_minutes": int(self.step.total_seconds() // 60),
                "values": self.values, "received": self.received.isoformat(), "source": self.source}

    @classmethod
    def from_store(cls, d: Optional[dict[str, Any]],
                   parse: Callable[[str], Optional[datetime]] = datetime.fromisoformat) -> Optional["Series"]:
        """Rebuild a series from storage; broken data gives None."""
        try:
            return cls(parse(d["start"]), timedelta(minutes=int(d["step_minutes"])),
                       [float(x) for x in d["values"]], parse(d["received"]), d.get("source"))
        except (KeyError, TypeError, ValueError):
            return None


def parse_forecast(data: dict[str, Any], now: datetime,
                   parse: Callable[[str], Optional[datetime]] = datetime.fromisoformat) -> dict[str, Series]:
    """Check the action data and build the given series.

    Args:
        data: action data (start, step_minutes, pv_kw and/or dunkelflaute, source).
        now: current time (received time, future limit).
        parse: datetime parser (Home Assistant passes its own).

    Returns:
        The series by name ("pv_kw", "dunkelflaute").

    Raises:
        ForecastError: invalid start, step, list or value; the error carries a text key.
    """
    # Start time: must exist, have a time zone and not lie too far ahead.
    raw_start = data.get("start")
    try:
        start = parse(str(raw_start)) if raw_start else None
    except ValueError:
        start = None
    if start is None:
        raise ForecastError("fc_start_missing")
    if start.tzinfo is None:
        raise ForecastError("fc_start_tz")
    if start > now + timedelta(days=2):
        raise ForecastError("fc_start_future")
    # Step length and optional model name.
    step_min = int(data.get("step_minutes") or 15)
    if step_min not in (5, 10, 15, 30, 60):
        raise ForecastError("fc_step")
    source = str(data["source"])[:80] if data.get("source") else None

    # Check each series that was given.
    out: dict[str, Series] = {}
    for key, (lo, hi) in SERIES.items():
        vals = data.get(key)
        if vals is None:
            continue
        if not isinstance(vals, (list, tuple)) or not vals:
            raise ForecastError("fc_list", key=key)
        if len(vals) > MAX_VALUES:
            raise ForecastError("fc_too_many", key=key, max=MAX_VALUES)
        clean = []
        for i, v in enumerate(vals):
            try:
                f = float(v)
            except (TypeError, ValueError) as err:
                raise ForecastError("fc_not_number", key=key, index=i) from err
            # NaN (f != f) and values outside the range are rejected.
            if f != f or not lo <= f <= hi:
                raise ForecastError("fc_range", key=key, index=i, value=v, lo=f"{lo:g}", hi=f"{hi:g}")
            clean.append(round(f, 4))
        out[key] = Series(start, timedelta(minutes=step_min), clean, now, source)
    if not out:
        raise ForecastError("fc_nothing")
    return out
