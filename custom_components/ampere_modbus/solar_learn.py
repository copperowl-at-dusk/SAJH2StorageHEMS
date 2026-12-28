"""Self-adapting solar forecast: archive, evaluation, meta forecast and plant model (pure logic).

Two kinds of error are learned separately (see konzept/solarprognose):

1. Weather error of each source: its forecast against the measured PV energy,
   per lead-time class.  It decides the weights of the meta forecast.
2. Plant error: measured PV against the *measured* irradiance (satellite).
   A Kalman filter estimates the effective peak power and its drift; a
   shading map by sun position collects what remains.

All errors are divided by the clear-sky energy of the interval, so a winter
quarter hour weighs as much as a summer one.

Time keys are minutes since the Unix epoch (UTC) as ``int``; the store uses
them as strings.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

# Relative import inside the integration, direct import in the tests.
try:
    from . import solar_geo as geo
except ImportError:  # pragma: no cover - standalone use in tests
    import solar_geo as geo

LEADS = ((0, 6), (6, 24), (24, 48))   # lead-time classes in hours
HALF_LIFE_DAYS = 21.0                 # memory of the error statistics
KEEP_DAYS = 30                        # archive length
PRIOR_VAR = 0.04                      # prior error variance (20 % of clear sky) for sources without data
PRIOR_N = 20.0                        # weight of the prior in samples
MIN_CS_KWH = 0.02                     # quarter hours with less clear-sky energy are not learned
MIN_ELEV = 5.0                        # degrees
Z = {"p10": -1.2816, "p25": -0.6745, "p50": 0.0, "p75": 0.6745, "p90": 1.2816}


def key(t: datetime) -> int:
    """Minutes since the epoch of a UTC moment."""
    return int(t.astimezone(timezone.utc).timestamp() // 60)


def from_key(k: int) -> datetime:
    """UTC moment of a key."""
    return datetime.fromtimestamp(int(k) * 60, timezone.utc)


def lead_class(lead_h: float) -> Optional[int]:
    """Index of the lead-time class, None beyond 48 h or in the past."""
    for i, (a, b) in enumerate(LEADS):
        if a <= lead_h < b:
            return i
    return None


@dataclass
class Stat:
    """Exponentially weighted statistics of one source and lead class.

    ``a`` is the bias factor (forecast × a ≈ measured), fitted by weighted
    least squares through the origin; ``var`` is the variance of the
    corrected, clear-sky-normalised error.
    """

    sff: float = 0.0    # Σ w f²   (normalised)
    sfy: float = 0.0    # Σ w f y
    sw: float = 0.0     # Σ w
    se: float = 0.0     # Σ w e    (e = corrected error, normalised)
    se2: float = 0.0    # Σ w e²
    n: int = 0          # samples ever
    t: Optional[int] = None   # key of the last update

    @property
    def a(self) -> float:
        """Bias factor, kept in 0.5 … 1.6 and pulled to 1 while there are few samples."""
        # Prior: PRIOR_N samples with factor 1 and a typical normalised forecast² of 0.1.
        prior = PRIOR_N * 0.1
        raw = (self.sfy + prior) / (self.sff + prior)
        return max(0.5, min(1.6, raw))

    @property
    def var(self) -> float:
        """Error variance with the prior mixed in (few samples → prior)."""
        return (self.se2 + PRIOR_N * PRIOR_VAR) / (self.sw + PRIOR_N)

    @property
    def bias(self) -> float:
        """Mean corrected error (normalised); should drift to 0."""
        return self.se / self.sw if self.sw > 0 else 0.0

    def update(self, f: float, y: float, cs: float, now_key: int) -> None:
        """Add one quarter hour: forecast f, measured y, clear-sky energy cs (all kWh)."""
        # A non-finite value would poison the sums for good: ignore it.
        if not all(math.isfinite(x) for x in (f, y, cs)) or cs <= 0:
            return
        # Forget with the half-life (time based, so night gaps do not matter).
        if self.t is not None:
            decay = 0.5 ** ((now_key - self.t) / 1440.0 / HALF_LIFE_DAYS)
            self.sff *= decay
            self.sfy *= decay
            self.sw *= decay
            self.se *= decay
            self.se2 *= decay
        self.t = now_key
        fn, yn = f / cs, y / cs
        e = self.a * fn - yn
        self.sff += fn * fn
        self.sfy += fn * yn
        self.sw += 1.0
        self.se += e
        self.se2 += e * e
        self.n += 1

    def as_dict(self) -> dict[str, Any]:
        """Plain dict for the store."""
        return {"sff": self.sff, "sfy": self.sfy, "sw": self.sw, "se": self.se, "se2": self.se2,
                "n": self.n, "t": self.t}

    @classmethod
    def from_dict(cls, d: Any) -> "Stat":
        """Statistics from the store (broken values give an empty statistic)."""
        try:
            st = cls(float(d["sff"]), float(d["sfy"]), float(d["sw"]), float(d["se"]), float(d["se2"]),
                     int(d["n"]), int(d["t"]) if d.get("t") is not None else None)
            if not all(math.isfinite(x) for x in (st.sff, st.sfy, st.sw, st.se, st.se2)):
                raise ValueError("not finite")
            return st
        except (KeyError, TypeError, ValueError):
            return cls()


@dataclass
class PlantFilter:
    """Kalman filter for the effective peak power k (kWp) and its drift d (kWp per day).

    Measurement model: measured energy y = k × h, where h is the model energy
    per kWp from the satellite irradiance (temperature and shading included).
    """

    k: float = 8.0
    d: float = 0.0
    p11: float = 1.0          # variance of k (kWp²)
    p12: float = 0.0
    p22: float = 1e-8         # variance of d
    t: Optional[int] = None   # key of the last update
    n: int = 0
    rejected: int = 0         # snow, outage, curtailment

    Q_K = 4e-6                # random walk of k per day (kWp²)
    Q_D = 1e-11               # random walk of d per day
    first: Optional[int] = None   # key of the first accepted sample (drift needs a long span)

    def predict(self, now_key: int) -> None:
        """Move the state to ``now_key`` (days since the last update)."""
        if self.t is None:
            self.t = now_key
            return
        dt = max(0.0, (now_key - self.t) / 1440.0)
        if dt <= 0:
            return
        self.k += self.d * dt
        # P = F P Fᵀ + Q with F = [[1, dt], [0, 1]].
        p11 = self.p11 + 2 * dt * self.p12 + dt * dt * self.p22 + self.Q_K * dt
        p12 = self.p12 + dt * self.p22
        p22 = self.p22 + self.Q_D * dt
        self.p11, self.p12, self.p22 = p11, p12, p22
        self.t = now_key

    def update(self, y: float, h: float, now_key: int) -> bool:
        """Use one measurement; returns False if it was rejected as implausible."""
        self.predict(now_key)
        expected = self.k * h
        # Measurement noise: satellite about 8 % per quarter, inflated ×4 in variance because the
        # satellite errors are correlated over hours and days (else σ_k becomes falsely small).
        r = 4.0 * ((0.08 * expected) ** 2 + 0.005 ** 2)
        s = h * h * self.p11 + r
        # Snow, outage or curtailment: far off the model (coarse gate) or beyond 3 σ of the innovation.
        if y < 0.3 * expected or y > 1.8 * expected or (self.n >= 20 and abs(y - expected) > 3.0 * math.sqrt(s)):
            self.rejected += 1
            return False
        k1, k2 = self.p11 * h / s, self.p12 * h / s
        innov = y - expected
        self.k += k1 * innov
        self.d += k2 * innov
        p11 = (1 - k1 * h) * self.p11
        p12 = (1 - k1 * h) * self.p12
        p22 = self.p22 - k2 * h * self.p12
        self.p11, self.p12, self.p22 = p11, p12, max(p22, 1e-14)
        self.n += 1
        if self.first is None:
            self.first = now_key
        return True

    @property
    def k_sigma(self) -> float:
        """Standard deviation of the peak power estimate (kWp)."""
        return math.sqrt(max(0.0, self.p11))

    @property
    def drift_per_year(self) -> Optional[float]:
        """Drift of the peak power in % per year; None before one year of data (seasons dominate)."""
        if self.first is None or self.t is None or (self.t - self.first) < 365 * 1440 or not self.k:
            return None
        return self.d * 365.0 / self.k * 100.0

    def as_dict(self) -> dict[str, Any]:
        """Plain dict for the store."""
        return {"k": self.k, "d": self.d, "p11": self.p11, "p12": self.p12, "p22": self.p22,
                "t": self.t, "n": self.n, "rejected": self.rejected, "first": self.first}

    @classmethod
    def from_dict(cls, d: Any, k0: float) -> "PlantFilter":
        """Filter from the store, or a fresh one starting at ``k0`` kWp."""
        try:
            f = cls(float(d["k"]), float(d["d"]), float(d["p11"]), float(d["p12"]), float(d["p22"]),
                    int(d["t"]) if d.get("t") is not None else None, int(d.get("n", 0)), int(d.get("rejected", 0)),
                    int(d["first"]) if d.get("first") is not None else None)
            if not all(math.isfinite(x) for x in (f.k, f.d, f.p11, f.p12, f.p22)) or not (0.2 * k0 <= f.k <= 3 * k0):
                raise ValueError("implausible")
            return f
        except (KeyError, TypeError, ValueError):
            return cls(k=k0)


@dataclass
class Shading:
    """Ratio measured / model by sun position (10° azimuth × 5° elevation)."""

    cells: dict[str, list[float]] = field(default_factory=dict)   # "az,el" → [mean ratio, count]

    @staticmethod
    def cell(az: float, elev: float) -> str:
        """Cell name of a sun position."""
        return f"{int(math.floor(az / 10.0)) * 10},{int(math.floor(elev / 5.0)) * 5}"

    def add(self, az: float, elev: float, ratio: float) -> None:
        """Add one clear-sky ratio (slow moving mean, 200 samples)."""
        c = self.cells.setdefault(self.cell(az, elev), [0.0, 0.0])
        c[1] = min(c[1] + 1, 200.0)
        c[0] += (ratio - c[0]) / c[1]

    def factor(self, az: float, elev: float) -> float:
        """Shading factor (1 without enough data), kept in 0.2 … 1.1."""
        c = self.cells.get(self.cell(az, elev))
        if not c or c[1] < 5:
            return 1.0
        return max(0.2, min(1.1, c[0]))


@dataclass
class Plant:
    """Plant description for the model."""

    lat: float
    lon: float
    tilt: float
    azimuth: float
    kwp_nominal: float


def model_energy_per_kwp(plant: Plant, t: datetime, poa: float, temp: Optional[float], wind: Optional[float],
                         shading: Optional[Shading] = None) -> float:
    """Model PV energy (kWh per kWp) of the quarter starting at ``t`` from the plane irradiance."""
    e = geo.pv_energy(poa, 1.0, temp, wind)
    if shading is not None and e > 0:
        elev, az = geo.sun_position(t + timedelta(minutes=7, seconds=30), plant.lat, plant.lon)
        e *= shading.factor(az, elev)
    return e


def combine(forecasts: dict[str, Optional[float]], stats: dict[str, Stat], cs: float,
            meta_stat: Optional[Stat] = None) -> Optional[dict[str, float]]:
    """Meta forecast of one quarter hour from the sources' forecasts (kWh).

    Each source is bias-corrected (× a) and weighted with 1 / error variance;
    the band comes from the combined variance.

    Returns:
        {"p10", "p25", "p50", "p75", "p90"} in kWh, or None without any forecast.
    """
    num = den = 0.0
    for src, f in forecasts.items():
        if f is None:
            continue
        st = stats.get(src) or Stat()
        w = 1.0 / max(1e-4, st.var)
        num += w * st.a * f
        den += w
    if den <= 0:
        return None
    p50 = num / den
    # Band: from the measured errors of the meta forecast itself once there are enough of them;
    # before that the best source's variance (sources share the weather models, so their
    # errors are correlated and averaging does not shrink the error much).
    best = min((stats.get(s) or Stat()).var for s, f in forecasts.items() if f is not None)
    var = meta_stat.var if meta_stat is not None and meta_stat.n >= 50 else best
    sigma = math.sqrt(max(var, 0.5 * best)) * cs
    hi = max(cs * 1.3, p50)
    return {name: max(0.0, min(hi, p50 + z * sigma)) for name, z in Z.items()}
