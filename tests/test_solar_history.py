"""Earlier period of the solar forecast for the card (needs Home Assistant; skipped without it)."""
import unittest
from datetime import datetime, timedelta, timezone

try:
    from custom_components.ampere_modbus import solar_ha
    from custom_components.ampere_modbus.solar_learn import key
    from custom_components.ampere_modbus import solar_sources as src
except Exception:  # Home Assistant not installed
    solar_ha = None

DAY = datetime(2026, 12, 10, tzinfo=timezone.utc)


@unittest.skipIf(solar_ha is None, "Home Assistant not installed")
class SolarHistory(unittest.TestCase):
    def setUp(self):
        c = solar_ha.SolarForecast.__new__(solar_ha.SolarForecast)
        c.archive = {s: [{}, {}, {}] for s in (*src.SOURCES, "meta")}
        c.measured, c.use = {}, {"forecast_solar": True}
        for q in range(96):
            k = key(DAY + timedelta(minutes=15 * q))
            c.measured[k] = 0.5
            c.archive["meta"][1][k] = [0.4, 12.0]
            c.archive["forecast_solar"][0][k] = [0.3, 2.0]
        c.measured[key(DAY - timedelta(days=1))] = 0.1   # outside the period
        self.c = c

    def test_period_values_in_kw(self):
        h = self.c.history(DAY, DAY + timedelta(days=1))
        self.assertEqual(len(h["measured"]), 96)
        self.assertEqual(h["measured"][0][1], 2.0)          # 0.5 kWh per quarter = 2 kW
        self.assertEqual(h["forecast_past"][0][1], 1.6)     # day-ahead meta value
        self.assertEqual(h["sources"]["forecast_solar"][0][1], 1.2)
        self.assertNotIn("open_meteo", h["sources"])        # source switched off
        self.assertEqual(h["keep_days"], 30)

    def test_empty_period(self):
        h = self.c.history(DAY + timedelta(days=5), DAY + timedelta(days=6))
        self.assertEqual((h["measured"], h["forecast_past"]), ([], []))

    def test_ws_command_registers(self):
        self.assertTrue(callable(solar_ha.async_register_ws))


if __name__ == "__main__":
    unittest.main()
