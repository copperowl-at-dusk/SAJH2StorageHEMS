"""Tests für das Lernmodell Tagesbilanz (reine Logik)."""

import importlib.util
import pathlib
import sys
import unittest
from datetime import date, datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ampere_modbus"
sys.path.insert(0, str(ROOT))  # lets the module import i18n directly
spec = importlib.util.spec_from_file_location("balance", ROOT / "balance.py")
bl = importlib.util.module_from_spec(spec)
sys.modules["balance"] = bl
spec.loader.exec_module(bl)

TZ = timezone(timedelta(hours=1))


def make_days(n, pv_peak=4.0, load=0.6, start=date(2026, 12, 1)):
    """Tage mit PV 9–15 Uhr; Überschuss geht in Batterie (bis voll) und Netz."""
    hours = []
    for d in range(n + 1):
        day = start + timedelta(days=d)
        soc = 30.0
        for h in range(24):
            t = datetime(day.year, day.month, day.day, h, tzinfo=TZ)
            pv = pv_peak if 9 <= h < 15 else 0.0
            if pv:
                surplus = pv - load
                chg = min(surplus, 3.0) if soc < 98 else 0.0
                soc = min(100.0, soc + chg / 20 * 100)
                hours.append(bl.Hour(t, pv=pv, chg=chg, exp=surplus - chg, soc_max=soc, has_energy=True))
            else:
                hours.append(bl.Hour(t, dis=load, soc_max=soc, has_energy=True))
    return hours


class BalanceTests(unittest.TestCase):
    def test_daily(self):
        days = bl.daily_balances(make_days(10), date(2026, 12, 11))
        self.assertEqual(len(days), 10)
        d = days[0]
        self.assertEqual((d.pv_start, d.pv_end), ("09:00", "15:00"))
        self.assertAlmostEqual(d.surplus_kwh, 6 * (4.0 - 0.6), places=2)   # Einspeisung + Ladung
        self.assertEqual(d.night_hours, 18.0)                              # 15:00 bis 09:00
        self.assertAlmostEqual(d.night_kwh, 18 * 0.6, places=2)
        self.assertAlmostEqual(d.load_kwh, 24 * 0.6, places=2)
        self.assertEqual(d.type, "surplus")
        self.assertIsNotNone(d.full_time)

    def test_today_excluded_and_gaps(self):
        hours = make_days(3)
        days = bl.daily_balances(hours, date(2026, 12, 3))
        self.assertEqual([d.day for d in days], ["2026-12-01", "2026-12-02"])
        gappy = [h for h in hours if not (h.start.day == 2 and h.start.hour < 6)]
        days = bl.daily_balances(gappy, date(2026, 12, 3))
        self.assertEqual([d.day for d in days], ["2026-12-01"])  # 2.12. lückenhaft

    def test_dark_and_deficit(self):
        dark = bl.daily_balances(make_days(4, pv_peak=0.7), date(2026, 12, 5))
        self.assertEqual(dark[0].type, "dark")
        deficit = bl.daily_balances(make_days(4, pv_peak=2.2), date(2026, 12, 5))
        self.assertEqual(deficit[0].type, "deficit")

    def test_spike_day_dropped_and_grid_charge_not_surplus(self):
        hours = make_days(3)
        hours[30].bad = True                        # 2.12. 06 Uhr gestört
        days = bl.daily_balances(hours, date(2026, 12, 4))
        self.assertNotIn("2026-12-02", [d.day for d in days])
        hours = make_days(2)
        h9 = next(h for h in hours if h.start.day == 1 and h.start.hour == 9)
        h9.chg += 2.0; h9.imp += 2.0                # Netzladung in der ersten PV-Stunde
        d = bl.daily_balances(hours, date(2026, 12, 3))[0]
        self.assertAlmostEqual(d.surplus_kwh, 6 * 3.4, places=2)

    def test_dst_night_hours(self):
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
        hours = []
        for day in (date(2026, 10, 24), date(2026, 10, 25), date(2026, 10, 26)):
            t = datetime(day.year, day.month, day.day, tzinfo=tz).astimezone(timezone.utc)
            end = datetime(day.year, day.month, day.day, tzinfo=tz) + timedelta(days=1)
            while t < end.astimezone(timezone.utc):
                lt = t.astimezone(tz)
                pv = 2.0 if 9 <= lt.hour < 15 else 0.0
                hours.append(bl.Hour(lt, pv=pv, exp=pv, dis=0 if pv else 0.5, has_energy=True))
                t += timedelta(hours=1)
        d = bl.daily_balances(hours, date(2026, 10, 26))[0]
        self.assertEqual(d.day, "2026-10-24")
        self.assertEqual(d.night_hours, 19.0)       # 15:00 bis 09:00 mit Zeitumstellung = 19 h

    def test_full_only_during_pv(self):
        hours = make_days(2)
        for h in hours:
            if h.start.hour < 6:
                h.soc_max = 100.0            # nachts aus dem Netz vollgeladen
            elif h.start.hour < 15:
                h.soc_max = 60.0
        d = bl.daily_balances(hours, date(2026, 12, 3))[0]
        self.assertIsNone(d.full_time)

    def test_absence_separated(self):
        hours = make_days(10)
        for h in hours:                              # Abwesenheit: halber Verbrauch nachts
            if h.start >= datetime(2026, 12, 8, 15, tzinfo=TZ) and not h.pv:
                h.dis = 0.3
        away = [(datetime(2026, 12, 8, 12, tzinfo=TZ), datetime(2026, 12, 12, tzinfo=TZ))]
        days = bl.daily_balances(hours, date(2026, 12, 11), away)
        self.assertEqual([d.day for d in days if d.absent], ["2026-12-08", "2026-12-09", "2026-12-10"])
        s = bl.summary(days)
        self.assertEqual(s["absent_days"], 3)
        self.assertAlmostEqual(s["night_kw"], 0.6, places=2)          # nur Anwesenheit
        self.assertAlmostEqual(s["absent_night_kw"], 0.3, places=2)

    def test_summary(self):
        s = bl.summary(bl.daily_balances(make_days(10), date(2026, 12, 11)))
        self.assertEqual(s["window_days"], 7)
        self.assertAlmostEqual(s["night_kw"], 0.6, places=2)
        self.assertAlmostEqual(s["need_12h_kwh"], 7.2, places=2)
        self.assertEqual(s["type"], "surplus")
        self.assertEqual(bl.summary([])["type"], "learning")


if __name__ == "__main__":
    unittest.main()


class StoredDaysTests(unittest.TestCase):
    def _day(self, day, **kw):
        base = dict(day=day, pv_kwh=10.0, load_kwh=12.0, surplus_kwh=5.0, night_kwh=8.0, night_hours=16.0,
                    pv_start="08:00", pv_end="16:00", full_time=None, ratio=0.6, type="deficit")
        base.update(kw)
        return bl.DayBalance(**base)

    def test_valid(self):
        days = [self._day("2026-12-20"), self._day("2026-12-21")]
        self.assertTrue(bl.stored_days_valid(days, date(2026, 12, 27)))

    def test_invalid(self):
        today = date(2026, 12, 27)
        self.assertFalse(bl.stored_days_valid([self._day("2026-12-27")], today))           # today not finished
        self.assertFalse(bl.stored_days_valid([self._day("2026-12-21"), self._day("2026-12-20")], today))  # order
        self.assertFalse(bl.stored_days_valid([self._day("2026-12-20", pv_kwh=-1)], today))
        self.assertFalse(bl.stored_days_valid([self._day("2026-12-20", pv_start="8 Uhr")], today))
        self.assertFalse(bl.stored_days_valid([self._day("2026-12-20", type="weird")], today))
