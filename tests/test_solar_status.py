"""Traffic lights of the solar sources (needs Home Assistant; skipped without it)."""
import unittest
from datetime import datetime, timedelta, timezone

try:
    from custom_components.ampere_modbus import solar_ha
    from custom_components.ampere_modbus import solar_sources as src
    from custom_components.ampere_modbus.solar_ha import Plant
except Exception:  # Home Assistant not installed
    solar_ha = None

NIGHT = datetime(2026, 12, 30, 22, 0, tzinfo=timezone.utc)   # 23:00 in Germany
NOON = datetime(2026, 12, 30, 11, 0, tzinfo=timezone.utc)


@unittest.skipIf(solar_ha is None, "Home Assistant not installed")
class SourceStatus(unittest.TestCase):
    def make(self):
        c = solar_ha.SolarForecast.__new__(solar_ha.SolarForecast)
        c.plant = Plant(lat=51.0, lon=7.0, tilt=30, azimuth=0, kwp_nominal=7.0)
        c.use = {"open_meteo": True, "forecast_solar": True, "solcast": True, "satellite": True}
        c.ok_at = {s: None for s in (*src.SOURCES, "satellite")}
        c.errors = {s: None for s in (*src.SOURCES, "satellite")}
        c.latest = {s: {} for s in src.SOURCES}
        c.solcast_calls = {}
        return c

    def test_solcast_waits_at_night_before_first_answer(self):
        c = self.make()
        self.assertEqual(c.status("solcast", NIGHT), "wait")
        self.assertEqual(c.status("solcast", NOON), "red")       # daylight: a request was possible

    def test_solcast_error_stays_red_at_night(self):
        c = self.make()
        c.errors["solcast"] = "HTTP 401"
        self.assertEqual(c.status("solcast", NIGHT), "red")

    def test_quota_used_up_waits(self):
        c = self.make()
        c.solcast_calls = {NOON.date().isoformat(): solar_ha.SOLCAST_PER_DAY}
        self.assertEqual(c.status("solcast", NOON), "wait")

    def test_other_sources_unchanged(self):
        c = self.make()
        self.assertEqual(c.status("satellite", NIGHT), "red")
        self.assertEqual(c.status("open_meteo", NIGHT), "red")

    def test_errors_survive_store(self):
        c = self.make()
        c.errors["satellite"] = "HTTP 400"
        c.archive = {s: [{}, {}, {}] for s in (*src.SOURCES, "meta")}
        c.stats = {s: [solar_ha.Stat(), solar_ha.Stat(), solar_ha.Stat()] for s in (*src.SOURCES, "meta")}
        c.measured, c.satellite, c.last_eval, c.last_plant_eval = {}, {}, None, None
        c.filter = solar_ha.PlantFilter(k=7.0)
        c.shading = solar_ha.Shading()
        c.fetched = {s: None for s in (*src.SOURCES, "satellite")}
        self.assertEqual(c._to_store()["errors"], {"satellite": "HTTP 400"})


if __name__ == "__main__":
    unittest.main()
