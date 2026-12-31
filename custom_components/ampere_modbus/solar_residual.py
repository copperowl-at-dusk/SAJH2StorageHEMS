"""Residual analysis and a small neural correction of the solar forecast (pure logic, R06).

1. **Residual analysis.** Every finished quarter hour compares the day-ahead meta
   forecast (P50, lead 6–24 h) with the measured PV energy.  The residual
   ``r = (measured − forecast) / clear-sky energy`` is collected per bin of five
   groups (time of day, sun elevation, month, sky, temperature) with a memory of
   60 days.  A bin whose mean residual is clearly away from zero becomes a
   *hint* (for example: "midday under-estimated by 8 % of clear sky").

2. **Neural correction.** A small multilayer perceptron (8 inputs, 8 hidden
   units, tanh) learns the residual from the same quarters, one step of
   gradient descent per quarter.  Its error is measured *before* it learns
   from a quarter (prequential), so the comparison with the uncorrected
   forecast is fair.  It is applied only when it has seen ``NN_DAYS`` days and
   its mean absolute error over the last weeks is clearly lower than without
   it.  The correction is limited to ±``MAX_CORR`` of the clear-sky energy.

No third-party libraries: the network is plain Python (a few hundred
multiplications per quarter hour).
"""

from __future__ import annotations

import math
import random
from typing import Any, Optional

HALF_LIFE_DAYS = 60.0      # memory of the residual statistics and the error comparison
MIN_N = 30.0               # effective samples before a bin can become a hint
HINT_PCT = 5.0             # |mean residual| in % of clear sky that makes a hint
NN_DAYS = 60               # days with data before the correction may be used
NN_DAY_MIN = 8             # quarters a day must have to count
GAIN_MIN = 0.03            # the correction must cut the mean absolute error by at least 3 %
MAX_CORR = 0.3             # correction limit (share of clear-sky energy)
LEARN_RATE = 0.03
REPLAY = 3                 # extra steps per quarter on older quarters (memory REPLAY_KEEP)
REPLAY_KEEP = 3000         # quarters kept for the replay (about 60–90 days)
L2 = 1e-4
HIDDEN = 8
INPUTS = 8
SEED = 20261231

GROUPS = ("hour", "elev", "month", "sky", "temp")
ELEV_BINS = ((5, 15), (15, 30), (30, 45), (45, 91))
SKY_BINS = (("overcast", 0.0, 0.3), ("mixed", 0.3, 0.7), ("clear", 0.7, 9.0))
TEMP_BINS = ((-50, 5), (5, 15), (15, 25), (25, 60))


def _decay(dt_min: float) -> float:
    """Weight factor for ``dt_min`` minutes of age."""
    return 0.5 ** (max(0.0, dt_min) / (HALF_LIFE_DAYS * 24 * 60))


def bins_of(hour: int, elev: float, month: int, sky: float, temp: Optional[float]) -> dict[str, str]:
    """Bin name of a quarter hour in each group (temperature only if known)."""
    out = {"hour": f"{hour:02d}", "month": f"{month:02d}"}
    for a, b in ELEV_BINS:
        if a <= elev < b:
            out["elev"] = f"{a}-{b if b < 90 else 90}"
    for name, a, b in SKY_BINS:
        if a <= sky < b:
            out["sky"] = name
    if temp is not None:
        for a, b in TEMP_BINS:
            if a <= temp < b:
                out["temp"] = f"{a}-{b}" if a > -50 and b < 60 else (f"<{b}" if a <= -50 else f">{a}")
    return out


class Residuals:
    """Exponentially weighted mean and spread of the residual per bin."""

    def __init__(self, cells: Optional[dict[str, list[float]]] = None) -> None:
        # "group/bin" → [weight, sum r, sum r², last key]
        self.cells: dict[str, list[float]] = cells or {}

    def update(self, k: int, r: float, bins: dict[str, str]) -> None:
        """Add one residual (share of clear sky) at time key ``k``."""
        for g, b in bins.items():
            c = self.cells.setdefault(f"{g}/{b}", [0.0, 0.0, 0.0, float(k)])
            f = _decay(k - c[3])
            c[0] = c[0] * f + 1.0
            c[1] = c[1] * f + r
            c[2] = c[2] * f + r * r
            c[3] = float(k)

    def stat(self, cell: str) -> Optional[dict[str, float]]:
        """Mean, standard error and effective samples of one bin."""
        c = self.cells.get(cell)
        if not c or c[0] <= 0:
            return None
        w, s, s2 = c[0], c[1], c[2]
        mean = s / w
        var = max(0.0, s2 / w - mean * mean)
        return {"mean": mean, "se": math.sqrt(var / w) if w > 1 else 1.0, "n": w}

    def table(self) -> dict[str, dict[str, dict[str, float]]]:
        """All bins: group → bin → {mean_pct, n}."""
        out: dict[str, dict[str, dict[str, float]]] = {}
        for cell in sorted(self.cells):
            g, b = cell.split("/", 1)
            st = self.stat(cell)
            if st:
                out.setdefault(g, {})[b] = {"mean_pct": round(st["mean"] * 100, 1), "n": round(st["n"], 1)}
        return out

    def hints(self, limit: int = 6) -> list[dict[str, Any]]:
        """Bins with a clear systematic error, largest first.

        A bin counts if it has at least ``MIN_N`` effective samples, its mean is at least
        ``HINT_PCT`` % of clear sky and more than twice its standard error away from zero.
        """
        out = []
        for cell in self.cells:
            st = self.stat(cell)
            if not st or st["n"] < MIN_N:
                continue
            m = st["mean"] * 100
            if abs(m) >= HINT_PCT and abs(st["mean"]) > 2 * st["se"]:
                g, b = cell.split("/", 1)
                out.append({"group": g, "bin": b, "mean_pct": round(m, 1), "n": round(st["n"], 1)})
        out.sort(key=lambda h: -abs(h["mean_pct"]))
        return out[:limit]


def features(f_cs: float, elev: float, az_rel: float, doy: int, hour: float, temp: Optional[float]) -> list[float]:
    """Inputs of the network (all roughly in −1 … 1)."""
    return [
        min(1.5, max(0.0, f_cs)) - 0.5,               # forecast clear-sky index
        math.sin(math.radians(max(0.0, elev))),        # sun height
        math.cos(math.radians(az_rel)),                # sun in front of / beside the modules
        math.sin(2 * math.pi * doy / 365.25), math.cos(2 * math.pi * doy / 365.25),
        math.sin(2 * math.pi * hour / 24), math.cos(2 * math.pi * hour / 24),
        (temp if temp is not None else 12.0) / 30.0,
    ]


class Correction:
    """Online multilayer perceptron for the residual (share of clear sky)."""

    def __init__(self, d: Optional[dict[str, Any]] = None) -> None:
        d = d or {}
        rnd = random.Random(SEED)
        s = 1.0 / math.sqrt(INPUTS)
        self.w1: list[list[float]] = d.get("w1") or [[rnd.uniform(-s, s) for _ in range(INPUTS)] for _ in range(HIDDEN)]
        self.b1: list[float] = d.get("b1") or [0.0] * HIDDEN
        self.w2: list[float] = d.get("w2") or [rnd.uniform(-0.1, 0.1) for _ in range(HIDDEN)]
        self.b2: float = float(d.get("b2") or 0.0)
        # Prequential mean absolute errors (weighted, same memory as the residuals): [weight, raw, corrected, last key]
        self.err: list[float] = list(d.get("err") or [0.0, 0.0, 0.0, 0.0])
        self.days: dict[str, int] = dict(d.get("days") or {})   # local date → quarters learned
        self.n: int = int(d.get("n") or 0)
        # Recent quarters [inputs…, target] for replay steps; the random generator is seeded (reproducible).
        self.buffer: list[list[float]] = [list(map(float, b)) for b in (d.get("buffer") or []) if len(b) == INPUTS + 1]
        self._rnd = random.Random(SEED + self.n)

    # ---------------------------------------------------------------- network
    def _forward(self, x: list[float]) -> tuple[list[float], float]:
        h = [math.tanh(sum(w * v for w, v in zip(row, x)) + b) for row, b in zip(self.w1, self.b1)]
        return h, sum(w * v for w, v in zip(self.w2, h)) + self.b2

    def predict(self, x: list[float]) -> float:
        """Correction (share of clear sky), limited to ±MAX_CORR."""
        _, out = self._forward(x)
        return max(-MAX_CORR, min(MAX_CORR, out))

    def learn(self, k: int, x: list[float], f_cs: float, y_cs: float, day: str) -> None:
        """First score the quarter (before learning), then one gradient step."""
        h, out = self._forward(x)
        corr = max(-MAX_CORR, min(MAX_CORR, out))
        f = _decay(k - self.err[3]) if self.err[0] > 0 else 1.0
        self.err = [self.err[0] * f + 1.0, self.err[1] * f + abs(y_cs - f_cs),
                    self.err[2] * f + abs(y_cs - (f_cs + corr)), float(k)]
        target = y_cs - f_cs
        self._step(x, h, out, target)
        # Replay: a few steps on older quarters, so the network does not only follow the last days.
        if self.buffer:
            for _ in range(REPLAY):
                b = self.buffer[self._rnd.randrange(len(self.buffer))]
                hb, ob = self._forward(b[:INPUTS])
                self._step(b[:INPUTS], hb, ob, b[INPUTS])
        self.buffer.append([*x, target])
        if len(self.buffer) > REPLAY_KEEP:
            del self.buffer[: len(self.buffer) - REPLAY_KEEP]
        self.days[day] = self.days.get(day, 0) + 1
        self.n += 1
        if len(self.days) > 400:                            # keep the store small
            for old in sorted(self.days)[: len(self.days) - 400]:
                del self.days[old]

    def _step(self, x: list[float], h: list[float], out: float, target: float) -> None:
        """One gradient step on ½(out − target)² with weight decay."""
        g = out - target                                   # d(½e²)/d out
        for j in range(HIDDEN):
            gh = g * self.w2[j] * (1.0 - h[j] * h[j])
            self.w2[j] -= LEARN_RATE * (g * h[j] + L2 * self.w2[j])
            row = self.w1[j]
            for i in range(INPUTS):
                row[i] -= LEARN_RATE * (gh * x[i] + L2 * row[i])
            self.b1[j] -= LEARN_RATE * gh
        self.b2 -= LEARN_RATE * g

    # ---------------------------------------------------------------- state
    @property
    def day_count(self) -> int:
        """Days with at least NN_DAY_MIN learned quarters."""
        return sum(1 for v in self.days.values() if v >= NN_DAY_MIN)

    def mae(self) -> tuple[Optional[float], Optional[float]]:
        """Mean absolute error without and with the correction (share of clear sky)."""
        if self.err[0] <= 0:
            return None, None
        return self.err[1] / self.err[0], self.err[2] / self.err[0]

    @property
    def useful(self) -> bool:
        """Enough days and a clear gain."""
        raw, cor = self.mae()
        return (self.day_count >= NN_DAYS and raw is not None and cor is not None and raw > 0
                and cor <= (1.0 - GAIN_MIN) * raw)

    def as_dict(self) -> dict[str, Any]:
        r = lambda v: round(v, 6)  # noqa: E731
        return {"w1": [[r(v) for v in row] for row in self.w1], "b1": [r(v) for v in self.b1],
                "w2": [r(v) for v in self.w2], "b2": r(self.b2), "err": self.err, "days": self.days, "n": self.n,
                "buffer": [[r(v) for v in b] for b in self.buffer]}


def apply(q: dict[str, float], corr: float, cs: float) -> dict[str, float]:
    """Shift all quantiles of one quarter by ``corr`` × clear-sky energy (kept within 0 … 1.3 × cs)."""
    hi = 1.3 * cs
    return {name: max(0.0, min(hi, v + corr * cs)) for name, v in q.items()}
