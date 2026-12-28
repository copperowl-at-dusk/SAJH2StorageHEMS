"""PV forecast sources: request URLs and response parsing (pure logic, no Home Assistant imports).

Every parser returns ``{interval_start_utc: value}`` on the 15-minute grid:

- Open-Meteo forecast and satellite: mean plane irradiance (W/m²) plus air
  temperature (°C) and wind (m/s) where available,
- Forecast.Solar and Solcast: PV energy of the interval (kWh), already for
  the configured peak power.

Hourly or half-hourly values are spread evenly over their quarter hours.
Timestamps: Open-Meteo is asked for Unix time (UTC), Solcast returns UTC
ISO times, Forecast.Solar returns local times with the UTC offset given in
its ``message.info.timezone``.
"""

from __future__ import annotations

import math

from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import urlencode

QUARTER = timedelta(minutes=15)

OPEN_METEO_FORECAST = "https://api.open-meteo.com/v1/dwd-icon"
OPEN_METEO_SATELLITE = "https://satellite-api.open-meteo.com/v1/archive"
FORECAST_SOLAR = "https://api.forecast.solar/estimate"
# Plausibility limits for answers of the providers (a broken or hostile answer must not poison learning).
MAX_ROWS = 2000                 # rows per answer (48 h in 5-minute steps is 576)
MAX_POA = 1500.0                # W/m² on the module plane
MAX_KW = 1000.0                 # kW of a rooftop (far above any home plant)
MAX_WH_PER_HOUR = 1_000_000.0   # Wh per period
WINDOW_PAST = timedelta(days=3)
WINDOW_FUTURE = timedelta(days=4)


def _in_window(t: datetime) -> bool:
    """True for times from 3 days ago to 4 days ahead."""
    now = datetime.now(timezone.utc)
    try:
        return now - WINDOW_PAST <= t <= now + WINDOW_FUTURE
    except TypeError:
        return False

SOLCAST = "https://api.solcast.com.au/rooftop_sites/{site}/forecasts"

# Sources: key → (label, kind) – kind "poa" (irradiance) or "energy" (kWh per interval).
SOURCES = {
    "open_meteo": ("Open-Meteo DWD ICON", "poa"),
    "solcast": ("Solcast", "energy"),
    "forecast_solar": ("Forecast.Solar", "energy"),
}


class SourceError(ValueError):
    """A response could not be read (the message says why, in English)."""


def _quarter(t: datetime) -> datetime:
    """Start of the quarter hour containing ``t`` (UTC)."""
    t = t.astimezone(timezone.utc)
    return t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)


def _spread(out: dict[datetime, float], start: datetime, length: timedelta, value: float, energy: bool) -> None:
    """Put one value over all quarter hours of ``[start, start + length)``.

    Energies are split (each quarter gets its share), irradiances are repeated.
    """
    n = max(1, int(length / QUARTER))
    for i in range(n):
        t = _quarter(start) + i * QUARTER
        out[t] = out.get(t, 0.0) + value / n if energy else value


# ---------------------------------------------------------------- Open-Meteo
def open_meteo_url(lat: float, lon: float, tilt: float, azimuth: float, hours: int = 48) -> str:
    """Forecast request: 15-minute plane irradiance, temperature and wind for ``hours``."""
    return OPEN_METEO_FORECAST + "?" + urlencode({
        "latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}", "tilt": f"{tilt:g}", "azimuth": f"{azimuth:g}",
        "minutely_15": "global_tilted_irradiance,temperature_2m,wind_speed_10m",
        "forecast_minutely_15": str(hours * 4 + 8), "wind_speed_unit": "ms", "timeformat": "unixtime",
        "timezone": "UTC",
    })


def open_meteo_satellite_url(lat: float, lon: float, tilt: float, azimuth: float, today: datetime,
                             days: int = 2) -> str:
    """Satellite request: measured plane irradiance of the last ``days`` days, native resolution (10 min)."""
    end = today.astimezone(timezone.utc).date()
    start = end - timedelta(days=days)
    return OPEN_METEO_SATELLITE + "?" + urlencode({
        "latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}", "tilt": f"{tilt:g}", "azimuth": f"{azimuth:g}",
        "hourly": "global_tilted_irradiance", "models": "satellite_radiation_seamless",
        "temporal_resolution": "native", "start_date": start.isoformat(), "end_date": end.isoformat(),
        "timeformat": "unixtime", "timezone": "UTC",
    })


def parse_open_meteo(data: Any) -> dict[datetime, dict[str, Optional[float]]]:
    """Open-Meteo minutely_15 / native response → {quarter start: {"poa", "temp", "wind"}}.

    Open-Meteo values are the mean of the *preceding* interval, so a value
    stamped 10:15 belongs to the quarter starting 10:00.

    Raises:
        SourceError: no time series in the response.
    """
    if not isinstance(data, dict):
        raise SourceError("no JSON object")
    block = data.get("minutely_15") or data.get("hourly")
    if not isinstance(block, dict) or not isinstance(block.get("time"), list):
        raise SourceError(str(data.get("reason") or "no time series"))
    times = block["time"][:MAX_ROWS]
    poa = block.get("global_tilted_irradiance") or []
    temp = block.get("temperature_2m") or []
    wind = block.get("wind_speed_10m") or []
    # Step from the first two stamps (15 min forecast; 10 min satellite native).
    step = timedelta(seconds=int(times[1]) - int(times[0])) if len(times) > 1 else QUARTER
    # Only the steps the APIs really use (5 … 60 min); anything else is a broken or hostile answer.
    if not timedelta(minutes=5) <= step <= timedelta(hours=1):
        raise SourceError(f"unexpected time step {step}")
    acc: dict[datetime, list[float]] = {}
    extra: dict[datetime, dict[str, Optional[float]]] = {}
    for i, ts in enumerate(times):
        try:
            end = datetime.fromtimestamp(int(ts), timezone.utc)
        except (TypeError, ValueError, OverflowError, OSError):
            continue
        if not _in_window(end):
            continue
        start = end - step
        v = _finite(poa[i] if i < len(poa) else None, 0.0, MAX_POA)
        if v is None:
            continue
        # Assign the interval to the quarter hours it overlaps (10-minute data spans two quarters).
        q = _quarter(start)
        while q < end:
            overlap = (min(q + QUARTER, end) - max(q, start)).total_seconds()
            if overlap > 0:
                a = acc.setdefault(q, [0.0, 0.0])
                a[0] += float(v) * overlap
                a[1] += overlap
                ex = extra.setdefault(q, {})
                tv = _finite(temp[i], -60.0, 70.0) if i < len(temp) else None
                if tv is not None:
                    ex["temp"] = tv
                wv = _finite(wind[i], 0.0, 80.0) if i < len(wind) else None
                if wv is not None:
                    ex["wind"] = wv
            q += QUARTER
    out = {}
    for q, (s, w) in acc.items():
        # Only quarters covered for most of their length.
        if w >= 0.6 * QUARTER.total_seconds():
            out[q] = {"poa": max(0.0, s / w), "temp": extra.get(q, {}).get("temp"), "wind": extra.get(q, {}).get("wind")}
    return out


# ---------------------------------------------------------------- Forecast.Solar
def forecast_solar_url(lat: float, lon: float, tilt: float, azimuth: float, kwp: float) -> str:
    """Public estimate: /estimate/lat/lon/declination/azimuth/kwp."""
    return f"{FORECAST_SOLAR}/{lat:.4f}/{lon:.4f}/{tilt:g}/{azimuth:g}/{kwp:g}"


def parse_forecast_solar(data: Any) -> dict[datetime, float]:
    """Forecast.Solar response → {quarter start: kWh}.

    ``result.watt_hours_period`` holds the energy (Wh) of the period that
    *ends* at the stamp; periods are usually one hour, shorter at sunrise.

    Raises:
        SourceError: error message or no data in the response.
    """
    if not isinstance(data, dict) or not isinstance(data.get("result"), dict):
        msg = (data or {}).get("message", {}) if isinstance(data, dict) else {}
        raise SourceError(str(msg.get("text") if isinstance(msg, dict) else msg) or "no result")
    periods = data["result"].get("watt_hours_period") or {}
    tz_name = ((data.get("message") or {}).get("info") or {}).get("timezone")
    offset = _offset_for(tz_name)
    stamps = []
    if not isinstance(periods, dict):
        raise SourceError("no periods")
    for key, wh in list(periods.items())[:MAX_ROWS]:
        try:
            local = datetime.fromisoformat(str(key).replace(" ", "T"))
        except ValueError:
            continue
        end = local.replace(tzinfo=offset) if local.tzinfo is None else local
        value = _finite(wh, 0.0, MAX_WH_PER_HOUR)
        if value is None or not _in_window(end):
            continue
        stamps.append((end, value))
    stamps.sort()
    out: dict[datetime, float] = {}
    prev_end = None
    for end, wh in stamps:
        # Length of the period: up to the previous stamp of the same day, at most one hour.
        length = timedelta(hours=1)
        if prev_end is not None and prev_end.date() == end.date():
            length = min(length, end - prev_end)
        start = end - length
        if length >= QUARTER:
            _spread(out, start, length, wh / 1000.0, energy=True)
        prev_end = end
    return out


def _offset_for(tz_name: Optional[str]):
    """UTC offset of a time zone name (Forecast.Solar gives e.g. "Europe/Berlin")."""
    try:
        from zoneinfo import ZoneInfo  # standard library

        return ZoneInfo(tz_name) if tz_name else timezone.utc
    except Exception:  # unknown zone: assume UTC
        return timezone.utc


# ---------------------------------------------------------------- Solcast
def solcast_url(site: str, hours: int = 48) -> str:
    """Rooftop site forecast in JSON for ``hours``."""
    return SOLCAST.format(site=site) + "?" + urlencode({"format": "json", "hours": str(hours)})


def parse_solcast(data: Any) -> tuple[dict[datetime, float], dict[datetime, tuple[float, float]]]:
    """Solcast response → ({quarter start: kWh}, {quarter start: (kWh P10, kWh P90)}).

    ``pv_estimate`` is the mean power (kW) of the period ending at ``period_end``.

    Raises:
        SourceError: error message or no forecasts.
    """
    if not isinstance(data, dict) or not isinstance(data.get("forecasts"), list):
        status = (data or {}).get("response_status", {}) if isinstance(data, dict) else {}
        raise SourceError(str(status.get("message") if isinstance(status, dict) else status) or "no forecasts")
    out: dict[datetime, float] = {}
    band: dict[datetime, tuple[float, float]] = {}
    for row in data["forecasts"][:MAX_ROWS]:
        if not isinstance(row, dict):
            continue
        try:
            end = datetime.fromisoformat(str(row["period_end"]).replace("Z", "+00:00"))
            length = _iso_duration(row.get("period", "PT30M"))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        kw = _finite(row.get("pv_estimate"), 0.0, MAX_KW)
        # Only the period lengths Solcast uses (5 … 60 min) and times near now.
        if kw is None or not timedelta(minutes=5) <= length <= timedelta(hours=1) or not _in_window(end):
            continue
        start = end - length
        hours = length.total_seconds() / 3600.0
        _spread(out, start, length, kw * hours, energy=True)
        lo, hi = _finite(row.get("pv_estimate10"), 0.0, MAX_KW), _finite(row.get("pv_estimate90"), 0.0, MAX_KW)
        if lo is not None and hi is not None:
            n = max(1, int(length / QUARTER))
            for i in range(n):
                band[_quarter(start) + i * QUARTER] = (float(lo) * hours / n, float(hi) * hours / n)
    return out, band


def _finite(v: Any, lo: float, hi: float) -> Optional[float]:
    """Float within [lo, hi], else None (rejects NaN, inf, strings and absurd values)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) and lo <= f <= hi else None


def _iso_duration(text: str) -> timedelta:
    """Minutes of a simple ISO 8601 duration such as PT30M or PT1H."""
    text = str(text).upper()
    if not text.startswith("PT"):
        raise ValueError(text)
    num, unit = text[2:-1], text[-1]
    return timedelta(minutes=float(num) * (60 if unit == "H" else 1 if unit == "M" else 1 / 60))
