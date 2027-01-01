"""Own price forecast beyond the known tariff prices (R05) – pure logic, no Home Assistant.

Three levels, the best available one is used per hour:

1. ``model``: nearest-neighbour estimate (KNN) of the day-ahead spot price from weather
   forecasts for Germany (wind, solar radiation, temperature), hour of day and type of day,
   converted to the own tariff price with a learned linear relation.  Needs the internet
   (weather forecast, spot price history for training).
2. ``profile``: the own recorded tariff prices of the last weeks per type of day and hour
   (works without the internet).
3. ``yesterday``: the same hour of the last known day ("tomorrow like today").

Every estimate carries a band: P10 (cautious, used for decisions), P50 and P90.
The quality is measured prequentially: as soon as a price becomes known, the estimate made
before is compared with it and with the "tomorrow like today" baseline.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

K = 25                       # neighbours
MAX_SAMPLES = 24 * 120       # hourly samples kept for the KNN (about 120 days)
PROFILE_DAYS = 28            # days of own prices for the fallback profile
PROFILE_HALF_LIFE = 10.0     # days
QUALITY_DAYS = 30            # rolling window of the quality measurement
QUALITY_MIN_DAYS = 14        # the estimate counts as proven only after this many days
MAP_MIN_PAIRS = 48           # hourly pairs spot/tariff before the learned relation is used
# Until then: typical German dynamic tariff = (spot + net fees, levies) × VAT (rough start values).
MAP_DEFAULT = (18.0, 1.19)   # ct/kWh offset, factor on the spot price (ct/kWh)

# Fixed German public holidays (month, day); movable ones are added by ``holidays_de``.
_FIXED_HOLIDAYS = ((1, 1), (5, 1), (10, 3), (12, 25), (12, 26))


def _easter(year: int) -> date:
    """Easter Sunday (Gregorian, anonymous algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def holidays_de(year: int) -> set[date]:
    """Nationwide German public holidays (enough for the price level; regional ones are left out)."""
    e = _easter(year)
    days = {date(year, m, d) for m, d in _FIXED_HOLIDAYS}
    days |= {e - timedelta(days=2), e + timedelta(days=1), e + timedelta(days=39), e + timedelta(days=50)}
    return days


def day_type(d: date) -> int:
    """0 workday, 1 Saturday, 2 Sunday or public holiday (also 24 and 31 December)."""
    if d in holidays_de(d.year) or (d.month == 12 and d.day in (24, 31)):
        return 2
    wd = d.weekday()
    return 2 if wd == 6 else 1 if wd == 5 else 0


def reduced_demand(d: date) -> bool:
    """Days with less demand than their day type suggests: 24 Dec – 1 Jan and bridge days.

    A bridge day is a workday between a public holiday and the weekend (e.g. the Friday
    after Ascension Day or the Monday before a Tuesday holiday).
    """
    if (d.month == 12 and d.day >= 24) or (d.month == 1 and d.day == 1):
        return True
    if day_type(d) != 0:
        return False
    hol = holidays_de(d.year) | holidays_de(d.year + 1) | holidays_de(d.year - 1)
    prev, nxt = d - timedelta(days=1), d + timedelta(days=1)
    return (prev in hol and day_type(nxt) != 0) or (nxt in hol and day_type(prev) != 0)


FEATURE_VERSION = 2          # 2: feature "reduced demand" (holiday season, bridge days) added


@dataclass
class Weather:
    """Weather for Germany at one hour (means over a few locations)."""

    wind: Optional[float] = None       # m/s at hub height
    solar: Optional[float] = None      # W/m² shortwave radiation
    temp: Optional[float] = None       # °C


def features(t: datetime, wx: Weather) -> Optional[tuple[float, ...]]:
    """Feature vector for the KNN, or None without weather."""
    if wx.wind is None or wx.solar is None:
        return None
    h = t.hour + t.minute / 60.0
    dt = day_type(t.date())
    return (math.sin(2 * math.pi * h / 24) * 1.0, math.cos(2 * math.pi * h / 24) * 1.0,
            0.8 if dt == 0 else 0.0, 0.8 if dt == 2 else 0.0,
            wx.wind / 6.0, wx.solar / 250.0, (wx.temp if wx.temp is not None else 8.0) / 12.0,
            0.8 if reduced_demand(t.date()) else 0.0)


def _wquantiles(pairs: list[tuple[float, float]], qs: Iterable[float]) -> list[float]:
    """Weighted quantiles of (value, weight)."""
    pairs = sorted(pairs)
    total = sum(w for _, w in pairs) or 1.0
    out = []
    for q in qs:
        acc = 0.0
        val = pairs[-1][0]
        for v, w in pairs:
            acc += w
            if acc >= q * total:
                val = v
                break
        out.append(val)
    return out


@dataclass
class Knn:
    """Nearest-neighbour estimate of the spot price (ct/kWh) from the features."""

    samples: list[tuple[str, tuple[float, ...], float]] = field(default_factory=list)   # (iso hour, features, ct)

    def add(self, when: datetime, feat: tuple[float, ...], spot_ct: float) -> None:
        key = when.replace(minute=0, second=0, microsecond=0).isoformat()
        self.samples = [s for s in self.samples if s[0] != key]
        self.samples.append((key, tuple(round(x, 4) for x in feat), round(float(spot_ct), 3)))
        if len(self.samples) > MAX_SAMPLES:
            self.samples.sort(key=lambda s: s[0])
            del self.samples[:len(self.samples) - MAX_SAMPLES]

    @property
    def days(self) -> int:
        return len({s[0][:10] for s in self.samples})

    def predict(self, feat: tuple[float, ...], before: Optional[str] = None) -> Optional[tuple[float, float, float]]:
        """(P10, P50, P90) spot in ct/kWh, or None with too few samples.

        ``before``: use only samples with an earlier key (no look at the hour being checked).
        """
        samples = self.samples if before is None else [s for s in self.samples if s[0] < before]
        if len(samples) < K * 4:
            return None
        dist = sorted((math.dist(feat, f), p) for _, f, p in samples)[:K]
        pairs = [(p, 1.0 / (d + 0.05)) for d, p in dist]
        p10, p50, p90 = _wquantiles(pairs, (0.1, 0.5, 0.9))
        return p10, p50, p90


@dataclass
class TariffMap:
    """Own tariff price (ct/kWh) = a + b × spot (ct/kWh), learned from hours with both prices."""

    pairs: list[tuple[str, float, float]] = field(default_factory=list)    # (iso hour, spot ct, tariff ct)

    def add(self, when: datetime, spot_ct: float, tariff_ct: float) -> None:
        key = when.replace(minute=0, second=0, microsecond=0).isoformat()
        self.pairs = [p for p in self.pairs if p[0] != key]
        self.pairs.append((key, float(spot_ct), float(tariff_ct)))
        self.pairs = sorted(self.pairs)[-24 * 60:]

    def coef(self) -> tuple[float, float]:
        if len(self.pairs) < MAP_MIN_PAIRS:
            return MAP_DEFAULT
        xs = [p[1] for p in self.pairs]
        ys = [p[2] for p in self.pairs]
        n = len(xs)
        mx, my = sum(xs) / n, sum(ys) / n
        vx = sum((x - mx) ** 2 for x in xs)
        if vx < 1e-6:
            return my - MAP_DEFAULT[1] * mx, MAP_DEFAULT[1]
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx
        b = min(1.6, max(0.8, b))            # plausible: VAT and percentage surcharges
        return my - b * mx, b

    def tariff(self, spot_ct: float) -> float:
        a, b = self.coef()
        return a + b * spot_ct


def profile_estimate(history: dict[str, float], when: datetime, today: date
                     ) -> Optional[tuple[float, float, float]]:
    """Fallback without the internet: own tariff prices of the last weeks, same type of day and hour.

    ``history``: ISO start of the hour → tariff price in ct/kWh.
    """
    dt = day_type(when.date())
    pairs, any_hour = [], []
    for iso, price in history.items():
        try:
            t = datetime.fromisoformat(iso)
        except ValueError:
            continue
        age = (today - t.date()).days
        if age < 0 or age > PROFILE_DAYS or t.hour != when.hour:
            continue
        w = 0.5 ** (age / PROFILE_HALF_LIFE)
        any_hour.append((price, w))
        if day_type(t.date()) == dt:
            pairs.append((price, w))
    use = pairs if len(pairs) >= 3 else any_hour
    if len(use) < 3:
        return None
    p10, p50, p90 = _wquantiles(use, (0.1, 0.5, 0.9))
    return p10, p50, p90


def yesterday_estimate(history: dict[str, float], when: datetime) -> Optional[tuple[float, float, float]]:
    """Last resort: the same hour on the latest day with a known price.

    The band comes from the same hour on the days of the last week that are known (at least the
    minimum band), so even this level says how uncertain it is.
    """
    same: list[float] = []
    for back in range(1, 8):
        iso = (when - timedelta(days=back)).replace(minute=0, second=0, microsecond=0).isoformat()
        if iso in history:
            same.append(history[iso])
    if not same:
        return None
    p = same[0]
    return min(p, min(same)), p, max(p, max(same))


# Smallest band around the middle value: no estimate is certain (± this share of |P50|, at least 1 ct).
MIN_BAND_SHARE = 0.08
MIN_BAND_CT = 1.0


def _widen(p10: float, p50: float, p90: float) -> tuple[float, float, float]:
    """Make the band at least the minimum width on both sides (never narrower than computed)."""
    half = max(MIN_BAND_CT, abs(p50) * MIN_BAND_SHARE)
    return min(p10, p50 - half), p50, max(p90, p50 + half)


@dataclass
class Quality:
    """Prequential error of the estimate and of the baseline "tomorrow like today"."""

    made: dict[str, tuple[float, str]] = field(default_factory=dict)     # iso hour → (P50 made earlier, source)
    errors: list[tuple] = field(default_factory=list)  # (iso hour, |estimate − real|, |base − real|, source)
    # Backtest on the learned days (see ``backtest``): {"days", "mae", "mae_base", "ok", "at"} or None.
    backtest: Optional[dict[str, Any]] = None

    def remember(self, iso: str, p50: float, source: str) -> None:
        self.made.setdefault(iso, (round(p50, 3), source))

    def score(self, iso: str, real: float, base: Optional[float]) -> None:
        """A price became known: compare the estimate made before (once per hour)."""
        est = self.made.pop(iso, None)
        if est is None or base is None:
            return
        self.errors.append((iso, abs(est[0] - real), abs(base - real), est[1]))

    def trim(self, today: date) -> None:
        cut = (today - timedelta(days=QUALITY_DAYS)).isoformat()
        self.errors = [e for e in self.errors if e[0][:10] >= cut]
        self.made = {k: v for k, v in self.made.items() if k[:10] >= cut}

    def live(self) -> dict[str, Any]:
        """Check of estimates made in advance since installation."""
        days = len({e[0][:10] for e in self.errors})
        if not self.errors:
            return {"days": 0, "mae": None, "mae_base": None, "ok": False}
        mae = sum(e[1] for e in self.errors) / len(self.errors)
        base = sum(e[2] for e in self.errors) / len(self.errors)
        return {"days": days, "mae": round(mae, 2), "mae_base": round(base, 2),
                "ok": days >= QUALITY_MIN_DAYS and mae < base}

    def summary(self) -> dict[str, Any]:
        """Quality for the plan: the live check, else the backtest on the learned days.

        The backtest counts only while the live check does not contradict it: from
        LIVE_VETO_DAYS checked days on, a live error at or above "like today" withdraws it.
        """
        q = self.live()
        bt = self.backtest or {}
        # The veto looks only at live estimates of the weather model (the backtest checked the model;
        # fallback estimates such as "like today" equal the baseline and must not count against it).
        model = [e for e in self.errors if len(e) > 3 and e[3] == "model"]
        m_days = len({e[0][:10] for e in model})
        veto = bool(model) and m_days >= LIVE_VETO_DAYS and \
            sum(e[1] for e in model) / len(model) >= sum(e[2] for e in model) / len(model)
        basis = "live" if q["ok"] else ("backtest" if bt.get("ok") and not veto else "none")
        return {**q, "ok": basis != "none", "basis": basis, "veto": veto, "model_days": m_days,
                "bt_days": bt.get("days", 0), "bt_mae": bt.get("mae"), "bt_mae_base": bt.get("mae_base"),
                "bt_ok": bool(bt.get("ok"))}


LIVE_VETO_DAYS = 3           # from this many live days on, a worse live check withdraws the backtest
BACKTEST_DAYS = 30           # days of the backtest (the most recent learned days)


def backtest(knn: Knn, slope: float = 1.0, days: int = BACKTEST_DAYS) -> dict[str, Any]:
    """Backtest of the weather model on the learned days, as if each day had been estimated in advance.

    For every hour of the last ``days`` learned days the model only uses samples of days
    at least two days earlier (an estimate is made one to two days ahead), and the
    baseline is "tomorrow like today" (the same hour one day earlier). Errors are on the
    spot price, converted to the tariff with the learned slope (the offset cancels).
    Days without enough earlier samples (fewer than QUALITY_MIN_DAYS) are skipped.
    """
    by_key = {k: (f, p) for k, f, p in knn.samples}
    all_days = sorted({k[:10] for k in by_key})
    test_days = all_days[-days:]
    err_m, err_b, used = [], [], set()
    for day in test_days:
        cut = (date.fromisoformat(day) - timedelta(days=1)).isoformat()   # samples strictly before D-1
        train = Knn(samples=[s for s in knn.samples if s[0][:10] < cut])
        if train.days < QUALITY_MIN_DAYS:
            continue
        for key, (feat, real) in by_key.items():
            if key[:10] != day:
                continue
            prev = (datetime.fromisoformat(key) - timedelta(days=1)).isoformat()
            if prev not in by_key:
                continue
            est = train.predict(feat)
            if est is None:
                continue
            err_m.append(abs(est[1] - real))
            err_b.append(abs(by_key[prev][1] - real))
            used.add(day)
    if not err_m:
        return {"days": 0, "mae": None, "mae_base": None, "ok": False}
    mae = slope * sum(err_m) / len(err_m)
    base = slope * sum(err_b) / len(err_b)
    return {"days": len(used), "mae": round(mae, 2), "mae_base": round(base, 2),
            "ok": len(used) >= QUALITY_MIN_DAYS and mae < base}


LEVEL_MIN_HOURS = 12         # known hours needed for the level correction
LEVEL_MAX_CT = 15.0          # the level correction is capped (a larger gap points to a data error)


def level_offset(pairs: Iterable[tuple[float, float]]) -> tuple[float, int]:
    """Level correction from (estimate, real) of hours whose price is already known.

    Median of real − estimate (robust against single spikes), capped at ±LEVEL_MAX_CT;
    0 with fewer than LEVEL_MIN_HOURS hours. It corrects what the weather model cannot
    see: the tariff offset not yet learned and a shift of the price level (fuel prices,
    season) since the learned days.
    """
    diffs = sorted(real - est for est, real in pairs)
    if len(diffs) < LEVEL_MIN_HOURS:
        return 0.0, len(diffs)
    n = len(diffs)
    med = diffs[n // 2] if n % 2 else (diffs[n // 2 - 1] + diffs[n // 2]) / 2
    return round(max(-LEVEL_MAX_CT, min(LEVEL_MAX_CT, med)), 2), n


def model_estimate(when: datetime, knn: Knn, tmap: TariffMap, wx: Optional[Weather],
                   before: Optional[str] = None) -> Optional[tuple[float, float, float]]:
    """Tariff price (P10, P50, P90) of the weather model alone, without level correction.

    ``before``: only samples with a key before this (UTC ISO) – for checking known hours
    without using them (or their own day) as neighbours.
    """
    if wx is None or knn.days < QUALITY_MIN_DAYS:
        return None
    feat = features(when, wx)
    spot = knn.predict(feat, before) if feat is not None else None
    if spot is None:
        return None
    a, b = tmap.coef()
    return tuple(a + b * x for x in spot)  # type: ignore[return-value]


def estimate(when: datetime, today: date, history: dict[str, float], knn: Knn, tmap: TariffMap,
             wx: Optional[Weather], offset: float = 0.0) -> Optional[tuple[float, float, float, str]]:
    """(P10, P50, P90, source) in ct/kWh tariff price for one hour, best level available.

    ``offset``: level correction (see ``level_offset``), applied to the weather model only.
    """
    m = model_estimate(when, knn, tmap, wx)
    if m is not None:
        p10, p50, p90 = _widen(*(x + offset for x in m))
        return round(p10, 2), round(p50, 2), round(p90, 2), "model"
    prof = profile_estimate(history, when, today)
    if prof is not None:
        p10, p50, p90 = _widen(*prof)
        return round(p10, 2), round(p50, 2), round(p90, 2), "profile"
    y = yesterday_estimate(history, when)
    if y is not None:
        p10, p50, p90 = _widen(*y)
        return round(p10, 2), round(p50, 2), round(p90, 2), "yesterday"
    return None


def end_value(points: list[tuple[datetime, float, float, float, str]], after: datetime,
              hours: float = 12.0) -> Optional[float]:
    """Cautious value (ct/kWh) of stored energy at the end of the known prices.

    Mean of the P10 estimates of the first ``hours`` after ``after`` (when the stored energy
    is used up at the latest), or None without estimates.
    """
    end = after + timedelta(hours=hours)
    vals = [p10 for t, p10, _p50, _p90, _src in points if after <= t < end]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 2)
