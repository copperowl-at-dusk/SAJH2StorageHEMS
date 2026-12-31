"""Tests for the own solar forecast: sun position, parsers, learning and combination."""

import math
import os
import random
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "custom_components", "ampere_modbus"))

import solar_geo as geo  # noqa: E402
import solar_learn as sl  # noqa: E402
import solar_sources as ss  # noqa: E402

UTC = timezone.utc
# Parser tests need a day inside the window of the plausibility check (3 days back … 4 ahead).
_D = datetime.now(timezone.utc) - timedelta(days=1)
Y, M, D = _D.year, _D.month, _D.day
REF_LOC = (50.94, 6.96)


class SunTests(unittest.TestCase):
    """Sun position and clear sky against known values."""

    def test_solar_noon_elevation(self):
        """Noon elevation at the reference location (51° N): about 62.5° at the June solstice, 15.6° in December."""
        best_june = max(geo.sun_position(datetime(2026, 6, 21, 10, m, tzinfo=UTC) + timedelta(minutes=0), *REF_LOC)[0]
                        for m in range(0, 60, 5))
        best_june = max(best_june, max(geo.sun_position(datetime(2026, 6, 21, 11, m, tzinfo=UTC), *REF_LOC)[0]
                                       for m in range(0, 60, 5)))
        self.assertAlmostEqual(best_june, 62.5, delta=0.4)
        best_dec = max(geo.sun_position(datetime(2026, 12, 21, 11, m, tzinfo=UTC), *REF_LOC)[0] for m in range(0, 60, 5))
        self.assertAlmostEqual(best_dec, 15.6, delta=0.4)

    def test_azimuth_convention(self):
        """Morning sun in the east (negative), afternoon in the west (positive)."""
        _, az_m = geo.sun_position(datetime(2026, 6, 21, 6, 0, tzinfo=UTC), *REF_LOC)
        _, az_a = geo.sun_position(datetime(2026, 6, 21, 16, 0, tzinfo=UTC), *REF_LOC)
        self.assertLess(az_m, -45)
        self.assertGreater(az_a, 45)

    def test_clear_sky_energy_season(self):
        """A south roof at 35° gets far more clear-sky energy at noon in June than in December, none at night."""
        june = geo.clear_sky_energy(datetime(2026, 6, 21, 11, 0, tzinfo=UTC), *REF_LOC, 35, 0, 8.0)
        dec = geo.clear_sky_energy(datetime(2026, 12, 21, 11, 0, tzinfo=UTC), *REF_LOC, 35, 0, 8.0)
        night = geo.clear_sky_energy(datetime(2026, 12, 21, 22, 0, tzinfo=UTC), *REF_LOC, 35, 0, 8.0)
        self.assertTrue(1.4 < june < 2.1, june)
        self.assertTrue(0.4 < dec < june, dec)
        self.assertEqual(night, 0.0)

    def test_pv_energy_temperature(self):
        """Hot cells give less energy than cold ones."""
        cold = geo.pv_energy(800, 8.0, air_c=-5, wind_ms=3)
        hot = geo.pv_energy(800, 8.0, air_c=30, wind_ms=0)
        self.assertGreater(cold, hot)
        self.assertAlmostEqual(geo.pv_energy(1000, 8.0, air_c=25 - 1000 / 31.84, wind_ms=1), 2.0, places=2)


class ParserTests(unittest.TestCase):
    """Responses of the three providers."""

    def test_open_meteo_values_belong_to_preceding_quarter(self):
        """A value stamped 10:15 is the mean of 10:00–10:15."""
        t0 = int(datetime(Y, M, D, 10, 15, tzinfo=UTC).timestamp())
        data = {"minutely_15": {"time": [t0, t0 + 900], "global_tilted_irradiance": [300.0, None],
                                "temperature_2m": [2.0, 2.1], "wind_speed_10m": [3.0, 3.0]}}
        out = ss.parse_open_meteo(data)
        q = datetime(Y, M, D, 10, 0, tzinfo=UTC)
        self.assertEqual(out[q]["poa"], 300.0)
        self.assertEqual(out[q]["temp"], 2.0)
        self.assertEqual(len(out), 1)

    def test_satellite_ten_minutes_to_quarters(self):
        """10-minute satellite values are averaged into quarter hours."""
        t = int(datetime(Y, M, D, 10, 10, tzinfo=UTC).timestamp())
        data = {"hourly": {"time": [t, t + 600, t + 1200], "global_tilted_irradiance": [100.0, 200.0, 300.0]}}
        out = ss.parse_open_meteo(data)
        q = datetime(Y, M, D, 10, 0, tzinfo=UTC)
        # 10:00–10:10 → 100 (10 min), 10:10–10:15 → 200 (5 min)
        self.assertAlmostEqual(out[q]["poa"], (100 * 600 + 200 * 300) / 900)

    def test_forecast_solar_hours_to_quarters(self):
        """Wh of the hour ending at the stamp, local time with the zone from the message."""
        data = {"result": {"watt_hours_period": {f"{Y}-{M:02d}-{D:02d} 10:00:00": 400, f"{Y}-{M:02d}-{D:02d} 11:00:00": 800}},
                "message": {"info": {"timezone": "Europe/Berlin"}}}
        out = ss.parse_forecast_solar(data)
        # 10:00–11:00 local = 09:00–10:00 UTC, 800 Wh → 0.2 kWh per quarter
        from zoneinfo import ZoneInfo
        q = datetime(Y, M, D, 10, 0, tzinfo=ZoneInfo("Europe/Berlin")).astimezone(UTC)
        self.assertAlmostEqual(out[q], 0.2)
        self.assertAlmostEqual(sum(out.values()), 1.2)

    def test_solcast_half_hours(self):
        """kW of the 30-minute period ending at period_end → kWh per quarter, with P10/P90."""
        data = {"forecasts": [{"pv_estimate": 2.0, "pv_estimate10": 1.0, "pv_estimate90": 3.0,
                               "period_end": f"{Y}-{M:02d}-{D:02d}T10:30:00.0000000Z", "period": "PT30M"}]}
        out, band = ss.parse_solcast(data)
        q = datetime(Y, M, D, 10, 0, tzinfo=UTC)
        self.assertAlmostEqual(out[q], 0.5)
        self.assertAlmostEqual(band[q][1], 0.75)

    def test_errors(self):
        """Error responses raise SourceError with the provider's text."""
        with self.assertRaises(ss.SourceError):
            ss.parse_open_meteo({"error": True, "reason": "bad"})
        with self.assertRaises(ss.SourceError):
            ss.parse_forecast_solar({"message": {"text": "Rate limit"}})
        with self.assertRaises(ss.SourceError):
            ss.parse_solcast({"response_status": {"message": "Too many"}})

    def test_urls(self):
        """URLs carry tilt and azimuth."""
        self.assertIn("tilt=35", ss.open_meteo_url(*REF_LOC, 35, 0))
        self.assertTrue(ss.forecast_solar_url(*REF_LOC, 35, 0, 8).endswith("/35/0/8"))
        self.assertIn("satellite_radiation_seamless",
                      ss.open_meteo_satellite_url(*REF_LOC, 35, 0, datetime(2026, 12, 28, tzinfo=UTC)))


class LearningTests(unittest.TestCase):
    """Error statistics, plant filter and meta forecast on synthetic data."""

    def test_bias_factor_and_weights(self):
        """A source 30 % too high gets factor ≈ 0.77; a noisy one gets less weight."""
        rnd = random.Random(1)
        good, high, noisy = sl.Stat(), sl.Stat(), sl.Stat()
        k = 0
        for _ in range(600):
            y = rnd.uniform(0.1, 1.0)
            cs = 1.0
            k += 15
            good.update(y * rnd.gauss(1, 0.05), y, cs, k)
            high.update(y * 1.3 * rnd.gauss(1, 0.05), y, cs, k)
            noisy.update(y * rnd.gauss(1, 0.4), y, cs, k)
        self.assertAlmostEqual(high.a, 1 / 1.3, delta=0.04)
        self.assertLess(good.var, noisy.var)
        m = sl.combine({"good": 0.5, "noisy": 0.9}, {"good": good, "noisy": noisy}, 1.0)
        self.assertLess(abs(m["p50"] - 0.5), abs(m["p50"] - 0.9))
        self.assertLess(m["p10"], m["p50"])
        self.assertLess(m["p50"], m["p90"])

    def test_no_source_gives_none(self):
        """Without any forecast there is no meta forecast."""
        self.assertIsNone(sl.combine({"a": None}, {}, 1.0))

    def test_plant_filter_finds_peak_power(self):
        """True 7.2 kWp, start 8.0: the filter converges within ±0.2 after 300 clear quarters."""
        rnd = random.Random(2)
        f = sl.PlantFilter(k=8.0)
        k = 0
        for _ in range(300):
            k += 15
            h = rnd.uniform(0.05, 0.25)
            f.update(7.2 * h * rnd.gauss(1, 0.06), h, k)
        self.assertAlmostEqual(f.k, 7.2, delta=0.2)
        self.assertLess(f.k_sigma, 0.2)

    def test_plant_filter_rejects_snow(self):
        """Almost no PV with good sun is rejected, not learned."""
        f = sl.PlantFilter(k=8.0)
        self.assertFalse(f.update(0.01, 0.2, 15))
        self.assertEqual(f.rejected, 1)
        self.assertEqual(f.k, 8.0)

    def test_lead_classes(self):
        """0–6, 6–24, 24–48 h; beyond 48 h nothing."""
        self.assertEqual(sl.lead_class(0.5), 0)
        self.assertEqual(sl.lead_class(12), 1)
        self.assertEqual(sl.lead_class(30), 2)
        self.assertIsNone(sl.lead_class(50))

    def test_store_round_trip(self):
        """Statistics and filter survive the store."""
        st = sl.Stat()
        st.update(0.5, 0.4, 1.0, 15)
        self.assertEqual(sl.Stat.from_dict(st.as_dict()).n, 1)
        f = sl.PlantFilter(k=7.9)
        self.assertEqual(sl.PlantFilter.from_dict(f.as_dict(), 8.0).k, 7.9)
        self.assertEqual(sl.PlantFilter.from_dict({"k": 99}, 8.0).k, 8.0)

    def test_band_from_meta_errors(self):
        """With enough samples the band follows the meta forecast's own errors."""
        src, meta = sl.Stat(), sl.Stat()
        k = 0
        for i in range(100):
            k += 15
            src.update(0.5, 0.5 + (0.05 if i % 2 else -0.05), 1.0, k)
            meta.update(0.5, 0.5 + (0.3 if i % 2 else -0.3), 1.0, k)
        narrow = sl.combine({"a": 0.5}, {"a": src}, 1.0)
        wide = sl.combine({"a": 0.5}, {"a": src}, 1.0, meta)
        self.assertGreater(wide["p90"] - wide["p10"], narrow["p90"] - narrow["p10"])

    def test_drift_only_after_a_year(self):
        """The drift is not reported before one year of samples."""
        f = sl.PlantFilter(k=8.0)
        f.update(1.6, 0.2, 15)
        self.assertIsNone(f.drift_per_year)
        f.update(1.6, 0.2, 15 + 366 * 1440)
        self.assertIsNotNone(f.drift_per_year)

    def test_bias_prior_pulls_to_one(self):
        """Three samples of a 20 % low source move the factor only part of the way."""
        st = sl.Stat()
        for k in (15, 30, 45):
            st.update(1.0, 0.8, 1.0, k)
        self.assertTrue(0.82 < st.a < 0.95, st.a)

    def test_shading_map(self):
        """A shaded sun position learns its factor; unknown cells stay 1."""
        sh = sl.Shading()
        for _ in range(10):
            sh.add(-60, 8, 0.5)
        self.assertAlmostEqual(sh.factor(-58, 9), 0.5, places=2)
        self.assertEqual(sh.factor(20, 30), 1.0)


if __name__ == "__main__":
    unittest.main()


class SourceHardeningTest(unittest.TestCase):
    """Broken or hostile answers of the providers must not poison learning or block the loop."""

    def test_open_meteo_rejects_odd_step_and_nan(self):
        now = int(datetime.now(timezone.utc).timestamp()) // 900 * 900
        with self.assertRaises(ss.SourceError):
            ss.parse_open_meteo({"minutely_15": {"time": [now, now + 10 * 365 * 86400], "global_tilted_irradiance": [1, 1]}})
        out = ss.parse_open_meteo({"minutely_15": {"time": [now + 900 * i for i in range(1, 5)],
                                                   "global_tilted_irradiance": [float("nan"), 1e9, 200.0, -5.0]}})
        self.assertTrue(all(v["poa"] == 200.0 for v in out.values()))

    def test_solcast_rejects_long_periods_and_nan(self):
        end = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
        rows = [{"period_end": end.isoformat(), "period": "PT8760H", "pv_estimate": 1.0},
                {"period_end": end.isoformat(), "period": "PT30M", "pv_estimate": float("nan")},
                {"period_end": (end + timedelta(minutes=30)).isoformat(), "period": "PT30M", "pv_estimate": 2.0},
                "not a row"]
        energy, _ = ss.parse_solcast({"forecasts": rows})
        self.assertAlmostEqual(sum(energy.values()), 1.0, places=6)   # only the valid 2 kW × 0.5 h

    def test_stat_ignores_non_finite(self):
        st = sl.Stat()
        st.update(float("nan"), 0.5, 1.0, 0)
        st.update(0.5, 0.5, 1.0, 15)
        self.assertTrue(math.isfinite(st.var))
