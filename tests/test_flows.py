"""Tests for the signed energy flows of the overview card."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "custom_components", "ampere_modbus"))

from flows import signed_flows  # noqa: E402


class SignedFlowTests(unittest.TestCase):
    """Sign from the direction words, house from the balance."""

    def test_grid_charging_night(self):
        """Night grid charging: import feeds house and battery."""
        f = signed_flows({"totalpvpower": 0, "batterypower": 3000, "batteryflow": -1, "gridpower": 3400, "gridflow": -1})
        self.assertEqual(f["battery"], 3000)
        self.assertEqual(f["grid"], 3400)
        self.assertEqual(f["house"], 400)

    def test_discharge_and_export(self):
        """Midday: PV covers the house, battery discharges, the rest is exported."""
        f = signed_flows({"totalpvpower": 5000, "batterypower": 500, "batteryflow": 1, "gridpower": 4700, "gridflow": 1})
        self.assertEqual(f["battery"], -500)
        self.assertEqual(f["grid"], -4700)
        self.assertEqual(f["house"], 800)

    def test_negative_magnitude_and_idle(self):
        """A signed register value is taken as a magnitude; direction 0 means no flow."""
        f = signed_flows({"totalpvpower": 0, "batterypower": -1200, "batteryflow": -1, "gridpower": 0, "gridflow": 0})
        self.assertEqual(f["battery"], 1200)
        self.assertEqual(f["grid"], 0.0)

    def test_missing_values(self):
        """Missing data gives None, and no house value."""
        f = signed_flows({"totalpvpower": 100})
        self.assertIsNone(f["battery"])
        self.assertIsNone(f["house"])

    def test_house_never_negative(self):
        """Measurement noise must not produce a negative consumption."""
        f = signed_flows({"totalpvpower": 0, "batterypower": 3000, "batteryflow": -1, "gridpower": 2900, "gridflow": -1})
        self.assertEqual(f["house"], 0.0)


if __name__ == "__main__":
    unittest.main()
