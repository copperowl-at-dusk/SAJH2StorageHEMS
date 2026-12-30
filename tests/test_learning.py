"""Tests of the learning progress format."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"))
import learning as L  # noqa: E402
import solar_geo as G  # noqa: E402
from solar_learn import Shading  # noqa: E402


class LearningTest(unittest.TestCase):
    def test_item(self):
        self.assertEqual(L.item("x", 7, 14)["pct"], 50)
        self.assertEqual(L.item("x", None, 14)["pct"], 0)
        self.assertEqual(L.item("x", 30, 14)["pct"], 100)
        self.assertEqual(L.item("x", 13.9, 14)["pct"], 99)   # 100 % only when complete

    def test_sun_cells(self):
        cells = L.sun_cells_year(50.94, 6.96, G.sun_position, Shading.cell)
        self.assertTrue(100 < len(cells) < 400)
        self.assertNotIn("0,70", cells)   # the sun never stands 70° high at the reference location


if __name__ == "__main__":
    unittest.main()
