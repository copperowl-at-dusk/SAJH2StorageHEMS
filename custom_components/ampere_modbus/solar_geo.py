"""Sun position, clear-sky irradiance and PV model (pure logic, no Home Assistant imports).

Own implementation, no libraries:

- sun position: NOAA solar calculator equations (accuracy about 0.01° in
  elevation for 1900–2100, far better than needed here),
- clear-sky irradiance: Meinel direct beam with the Kasten–Young air mass,
  diffuse about 10 % of the beam, isotropic sky on the tilted plane,
- PV power: peak power × plane irradiance / 1000 W/m² × temperature factor,
  cell temperature after Faiman (air temperature, irradiance, wind).

All functions take UTC datetimes.  Azimuth convention: 0° = south,
−90° = east, +90° = west (as Open-Meteo and Forecast.Solar's "az").
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Optional

SOLAR_CONSTANT = 1361.0       # W/m²
ALBEDO = 0.2                  # ground reflection
GAMMA = -0.0035               # power temperature coefficient per K (crystalline silicon)
FAIMAN_U0, FAIMAN_U1 = 25.0, 6.84   # W/(m²K), W s/(m³K)
STEP = timedelta(minutes=15)


def sun_position(when: datetime, lat: float, lon: float) -> tuple[float, float]:
    """Elevation and azimuth of the sun in degrees (azimuth 0 = south, west positive).

    Args:
        when: moment (timezone-aware; converted to UTC).
        lat, lon: position in degrees (east positive).
    """
    t = when.astimezone(timezone.utc)
    # Julian century from J2000.
    jd = (t - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400.0 + 2451545.0
    jc = (jd - 2451545.0) / 36525.0
    # Geometric mean longitude and anomaly of the sun, eccentricity of the earth's orbit.
    l0 = (280.46646 + jc * (36000.76983 + jc * 0.0003032)) % 360.0
    m = 357.52911 + jc * (35999.05029 - 0.0001537 * jc)
    e = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc)
    mr = math.radians(m)
    # Equation of centre, true and apparent longitude.
    c = (math.sin(mr) * (1.914602 - jc * (0.004817 + 0.000014 * jc))
         + math.sin(2 * mr) * (0.019993 - 0.000101 * jc) + math.sin(3 * mr) * 0.000289)
    true_long = l0 + c
    omega = 125.04 - 1934.136 * jc
    app_long = true_long - 0.00569 - 0.00478 * math.sin(math.radians(omega))
    # Obliquity of the ecliptic and declination.
    eps0 = 23.0 + (26.0 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60.0) / 60.0
    eps = math.radians(eps0 + 0.00256 * math.cos(math.radians(omega)))
    decl = math.asin(math.sin(eps) * math.sin(math.radians(app_long)))
    # Equation of time (minutes).
    y = math.tan(eps / 2) ** 2
    l0r = math.radians(l0)
    eot = 4 * math.degrees(y * math.sin(2 * l0r) - 2 * e * math.sin(mr) + 4 * e * y * math.sin(mr) * math.cos(2 * l0r)
                           - 0.5 * y * y * math.sin(4 * l0r) - 1.25 * e * e * math.sin(2 * mr))
    # True solar time and hour angle.
    minutes = t.hour * 60 + t.minute + t.second / 60.0
    tst = (minutes + eot + 4 * lon) % 1440.0
    ha = math.radians(tst / 4.0 - 180.0)
    latr = math.radians(lat)
    cos_zen = math.sin(latr) * math.sin(decl) + math.cos(latr) * math.cos(decl) * math.cos(ha)
    zen = math.acos(max(-1.0, min(1.0, cos_zen)))
    elev = 90.0 - math.degrees(zen)
    # Azimuth measured from south, west positive.
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(latr) - math.tan(decl) * math.cos(latr)))
    return elev, az


def incidence_cos(elev: float, az: float, tilt: float, plane_az: float) -> float:
    """Cosine of the angle between the sun and the module normal (0 if behind the plane)."""
    zen, el = math.radians(90.0 - elev), math.radians(elev)
    cos_t = (math.cos(zen) * math.cos(math.radians(tilt))
             + math.sin(zen) * math.sin(math.radians(tilt)) * math.cos(math.radians(az - plane_az)))
    return max(0.0, cos_t) if el > 0 else 0.0


def clear_sky_poa(when: datetime, lat: float, lon: float, tilt: float, plane_az: float) -> float:
    """Clear-sky irradiance on the module plane in W/m² (simple model, for normalising errors)."""
    elev, az = sun_position(when, lat, lon)
    if elev <= 0:
        return 0.0
    zen = math.radians(90.0 - elev)
    # Kasten–Young air mass and Meinel beam irradiance.
    am = 1.0 / (math.cos(zen) + 0.50572 * (96.07995 - math.degrees(zen)) ** -1.6364)
    dni = SOLAR_CONSTANT * 0.7 ** (am ** 0.678)
    dhi = 0.1 * dni
    ghi = dni * math.cos(zen) + dhi
    beam = dni * incidence_cos(elev, az, tilt, plane_az)
    sky = dhi * (1 + math.cos(math.radians(tilt))) / 2
    ground = ghi * ALBEDO * (1 - math.cos(math.radians(tilt))) / 2
    return beam + sky + ground


def clear_sky_energy(start: datetime, lat: float, lon: float, tilt: float, plane_az: float,
                     kwp: float, step: timedelta = STEP) -> float:
    """Clear-sky PV energy (kWh) of one interval, from three sample points (Simpson)."""
    mid = start + step / 2
    vals = [clear_sky_poa(t, lat, lon, tilt, plane_az) for t in (start, mid, start + step)]
    poa = (vals[0] + 4 * vals[1] + vals[2]) / 6.0
    return kwp * poa / 1000.0 * step.total_seconds() / 3600.0


def cell_temperature(air_c: Optional[float], poa: float, wind_ms: Optional[float]) -> float:
    """Module temperature after Faiman (°C); 10 °C air and 1 m/s wind if unknown."""
    air = 10.0 if air_c is None else air_c
    wind = 1.0 if wind_ms is None else max(0.0, wind_ms)
    return air + poa / (FAIMAN_U0 + FAIMAN_U1 * wind)


def pv_energy(poa: float, kwp: float, air_c: Optional[float] = None, wind_ms: Optional[float] = None,
              gamma: float = GAMMA, step: timedelta = STEP, ac_limit_kw: Optional[float] = None) -> float:
    """PV energy (kWh) of one interval from the mean plane irradiance (W/m²)."""
    if poa <= 0:
        return 0.0
    tc = cell_temperature(air_c, poa, wind_ms)
    kw = kwp * poa / 1000.0 * (1.0 + gamma * (tc - 25.0))
    if ac_limit_kw:
        kw = min(kw, ac_limit_kw)
    return max(0.0, kw) * step.total_seconds() / 3600.0


def floor_quarter(t: datetime) -> datetime:
    """Start of the 15-minute interval containing ``t`` (UTC)."""
    t = t.astimezone(timezone.utc)
    return t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)
