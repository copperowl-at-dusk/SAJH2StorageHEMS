"""Learning progress: one common format for every learning part of the integration.

Each item says how far a learner is, so the cards can show where the system stands:
``{"id": name, "pct": 0…100, "have": amount so far, "need": amount for "fully learned", "unit": "days" | "values"}``.

"Fully learned" means the learner has the data it is designed for (for example
14 days for the consumption profile); it keeps learning afterwards.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

# Targets: amount of data a learner is designed for.
DAY_TYPE_DAYS = 7          # moving window of the daily balance (day type from 3 days)
LOAD_PROFILE_DAYS = 14     # consumption profile per hour (predictive grid charging)
PV_PROFILE_DAYS = 7        # PV profile per hour
DAILY_LOAD_DAYS = 14       # daily load of the backup reserve
SHIFT_DAYS = 14            # learned release offset of the solar shift
SOURCE_SAMPLES = 300       # daylight quarters per source and lead class (error and factor)
PLANT_SAMPLES = 200        # clear-sky quarters for the effective peak power
DRIFT_DAYS = 365           # span for the drift of the peak power
SHADING_MIN = 5            # samples per sun-position cell before it is used
EXTRA_HOURS = 24           # hours inside higher-demand periods for the learned factor
RESIDUAL_DAYS = 30         # days of residuals before the hints are reliable in every bin group


def item(name: str, have: Optional[float], need: float, unit: str = "days") -> dict[str, Any]:
    """One progress item; ``have`` None counts as 0."""
    h = max(0.0, float(have or 0))
    pct = int(min(100, math.floor(h / need * 100))) if need > 0 else 100
    return {"id": name, "pct": pct, "have": round(h, 1) if h % 1 else int(h), "need": need, "unit": unit}


def sun_cells_year(lat: float, lon: float, sun_position, cell, min_elev: float = 5.0, year: int = 2025) -> set[str]:
    """Sun-position cells the sun passes above ``min_elev`` during one year (hourly samples).

    Args:
        sun_position: function (time, lat, lon) -> (elevation, azimuth).
        cell: function (azimuth, elevation) -> cell name.
    """
    out: set[str] = set()
    t = datetime(year, 1, 1, tzinfo=timezone.utc)
    end = t + timedelta(days=365)
    while t < end:
        elev, az = sun_position(t, lat, lon)
        if elev >= min_elev:
            out.add(cell(az, elev))
        t += timedelta(hours=1)
    return out
