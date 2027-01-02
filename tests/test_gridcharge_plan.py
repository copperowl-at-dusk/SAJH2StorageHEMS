"""Tests für die Planung der Netzladung (reine Logik)."""

import importlib.util
import pathlib
import sys
import unittest
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
sys.path.insert(0, str(ROOT))  # lets the module import i18n directly
spec = importlib.util.spec_from_file_location("gridcharge_plan", ROOT / "gridcharge_plan.py")
gp = importlib.util.module_from_spec(spec)
sys.modules["gridcharge_plan"] = gp
spec.loader.exec_module(gp)

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 27, 0, 0, tzinfo=TZ)


def hourly(prices, start=T0):
    return [gp.PriceSlot(start + timedelta(hours=i), start + timedelta(hours=i + 1), p)
            for i, p in enumerate(prices)]


class PlanTests(unittest.TestCase):
    def base(self, **kw):
        d = dict(now=T0, slots=hourly([30, 22, 18, 19, 25, 35, 40, 38]), mode="limit",
                 soc=50.0, capacity_kwh=20.0, target_soc=80.0, charge_kw=3.0,
                 price_limit=23.0, efficiency=0.9)
        d.update(kw)
        return gp.PlanInput(**d)

    def test_estimated_hours_get_a_threshold_and_known_ones_reach_the_end(self):
        """With estimates in the plan every known interval has its threshold; estimated hours get one too."""
        known = hourly([30, 22, 18, 19])
        est = hourly([35, 36, 40, 41, 38, 37, 36], start=T0 + timedelta(hours=4))
        r = gp.plan(self.base(slots=known, mode="auto", min_spread=5.0, est_slots=est))
        self.assertEqual(sorted(r.slot_thresholds), [s.start for s in known])
        self.assertEqual(sorted(r.est_thresholds), [s.start for s in est[:3]])   # the last 3 lack 4 later hours
        without = gp.plan(self.base(slots=known, mode="auto", min_spread=5.0))
        self.assertEqual(without.est_thresholds, {})
        self.assertEqual(len(without.slot_thresholds), 0)          # 4 known hours: no interval has 4 later ones
        limit = gp.plan(self.base(slots=known, est_slots=est))
        self.assertEqual(limit.est_thresholds, {})

    def test_display_line_with_estimate_when_it_does_not_count(self):
        """Estimate not in the plan: decisions unchanged, the chart still gets the line with the estimate."""
        known = hourly([30, 22, 18, 19, 25, 35, 40, 38])
        show = hourly([45, 46, 50, 52, 48, 47, 46], start=T0 + timedelta(hours=8))
        base = gp.plan(self.base(slots=known, mode="auto", min_spread=5.0))
        r = gp.plan(self.base(slots=known, mode="auto", min_spread=5.0, show_est_slots=show))
        self.assertEqual(r.slot_thresholds, base.slot_thresholds)       # decision threshold unchanged
        self.assertEqual(r.selected, base.selected)
        self.assertEqual(sorted(r.show_thresholds), [s.start for s in known])   # every known interval
        self.assertEqual(len(r.est_thresholds), 3)
        self.assertGreater(r.show_thresholds[known[-1].start], 35.0)    # no drop at the end of the known prices
        used = gp.plan(self.base(slots=known, mode="auto", min_spread=5.0, est_slots=show, show_est_slots=show))
        self.assertEqual(used.show_thresholds, {})                      # in the plan: the solid line already has it

    def test_off(self):
        self.assertEqual(gp.plan(self.base(mode="off")).status, "off")

    def test_limit_picks_cheapest_covering_need(self):
        r = gp.plan(self.base())
        # 6 kWh fehlen, ÷ √0,9 ≈ 6,32 kWh Netz; 3 kW → 3 Stunden; unter 23 ct: 22, 18, 19
        self.assertEqual([s.price for s in r.selected], [22, 18, 19])
        self.assertAlmostEqual(r.grid_kwh, 6.32, places=2)
        self.assertEqual(r.status, "planned")
        self.assertEqual(r.next_block, (T0 + timedelta(hours=1), T0 + timedelta(hours=4)))

    def test_only_as_many_as_needed(self):
        r = gp.plan(self.base(soc=72.0))  # 1,6 kWh → ein Intervall
        self.assertEqual([s.price for s in r.selected], [18])

    def test_full(self):
        self.assertEqual(gp.plan(self.base(soc=85.0)).status, "full")

    def test_waiting_when_limit_too_low(self):
        r = gp.plan(self.base(price_limit=10))
        self.assertEqual(r.status, "waiting")
        self.assertFalse(r.selected)

    def test_auto_spread(self):
        r = gp.plan(self.base(mode="auto", min_spread=5.0))
        # Referenz 75-%-Quantil von [30,22,18,19,25,35,40,38] = 35,75 (Anzeige)
        self.assertAlmostEqual(r.reference_price, 35.75, places=2)
        # Anzeige: höchste Schwelle der gewählten Intervalle (19 ct um 03 Uhr: 38,5 × 0,9 − 5)
        self.assertAlmostEqual(r.threshold, 29.65, places=2)
        self.assertEqual([s.price for s in r.selected], [22, 18, 19])

    def test_auto_no_spread_flat_prices(self):
        r = gp.plan(self.base(mode="auto", slots=hourly([30] * 8)))
        self.assertEqual(r.status, "waiting")

    def test_charging_now(self):
        r = gp.plan(self.base(now=T0 + timedelta(hours=2, minutes=10)))
        self.assertEqual(r.status, "charging")
        self.assertEqual(r.current_block[1], T0 + timedelta(hours=4))

    def test_partial_slot_reduces_energy(self):
        # 50 min Rest im Intervall 18 ct → 2,5 kWh statt 3 kWh
        r = gp.plan(self.base(now=T0 + timedelta(hours=2, minutes=10), soc=72.0))
        self.assertEqual([s.price for s in r.selected], [18])

    def test_pv_forecast_lowers_target(self):
        r = gp.plan(self.base(pv_forecast_kwh=4.0, pv_credit=50))
        # 80 % − 4 × 0,5 / 20 × 100 = 70 %
        self.assertEqual(r.target_eff, 70.0)
        self.assertAlmostEqual(r.need_kwh, 4.0)

    def test_no_data(self):
        self.assertEqual(gp.plan(self.base(soc=None)).status, "no_data")
        self.assertEqual(gp.plan(self.base(slots=[])).status, "no_prices")

    def test_quarter_hours_from_entries(self):
        entries = [{"start_time": (T0 + timedelta(minutes=15 * i)).isoformat(), "price": 0.2 + i / 100}
                   for i in range(4)]
        slots = gp.slots_from_entries(entries, offset_ct=1.0)
        self.assertEqual(slots[0].end - slots[0].start, timedelta(minutes=15))
        self.assertEqual(slots[-1].end - slots[-1].start, timedelta(minutes=15))
        self.assertAlmostEqual(slots[1].price, 22.0)

    def test_write_window_midnight(self):
        now = T0 + timedelta(hours=23, minutes=5)
        blk = (T0 + timedelta(hours=23), T0 + timedelta(hours=25))
        self.assertEqual(gp.write_window(blk, now), ("23:00", "23:59"))
        self.assertEqual(gp.write_window(blk, now + timedelta(hours=1)), ("00:00", "01:00"))


if __name__ == "__main__":
    unittest.main()
