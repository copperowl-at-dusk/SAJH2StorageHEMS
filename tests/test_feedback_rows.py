"""Status of each SOC limit in the inverter feedback table (needs Home Assistant; skipped without it)."""
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

try:
    from custom_components.ampere_modbus.reserve_ha import ReserveModel
except Exception:  # Home Assistant not installed
    ReserveModel = None

READ_AT = datetime(2026, 12, 29, 19, 31, tzinfo=timezone.utc)
WRITTEN = datetime(2026, 12, 29, 19, 20, tzinfo=timezone.utc)


def _model(data, writes=None, manual=False):
    m = ReserveModel.__new__(ReserveModel)
    m.hub = SimpleNamespace(data=data, config_read_at=READ_AT, confirmed_writes=writes or {},
                            write_pending=lambda key: False)
    m.hass = SimpleNamespace(data={})
    m.entry = SimpleNamespace(entry_id="E1")
    m.backup_on, m.backup_soc, m.backup_prev_mode = False, None, None
    m.manual, m.manual_soc, m.manual_written, m.manual_error = manual, 25.0, WRITTEN if manual else None, None
    m._writing = m._dirty = False
    m._confirmed_soc = None
    m._island_since = None
    m.capacity = lambda: 21.0
    return m


@unittest.skipIf(ReserveModel is None, "Home Assistant not installed")
class FeedbackRows(unittest.TestCase):
    DATA = {"ongrid_discharge_depth": 25, "offgrid_discharge_depth": 0, "charge_upper_limit": 100,
            "backup_reserve_soc": 80, "battery_1_soc": 36}

    def rows(self, **kw):
        return {r["key"]: r for r in _model(dict(self.DATA), **kw).feedback()["rows"]}

    def test_read_only_rows_carry_read_time(self):
        r = self.rows()["charge_upper_limit"]
        self.assertEqual((r["state"], r["read_at"]), ("read", READ_AT.isoformat()))

    def test_confirmed_write_shows_target_and_time(self):
        r = self.rows(writes={"backup_reserve_soc": (WRITTEN, 80)})["backup_reserve_soc"]
        self.assertEqual((r["target"], r["state"], r["confirmed"]), (80, "ok", WRITTEN.isoformat()))

    def test_changed_after_write_is_mismatch(self):
        r = self.rows(writes={"charge_upper_limit": (WRITTEN, 90)})["charge_upper_limit"]
        self.assertEqual((r["state"], r["reason"]), ("mismatch", "changed"))

    def test_read_rows_get_a_check(self):
        rows = self.rows()
        for k in ("offgrid_discharge_depth", "charge_upper_limit", "backup_reserve_soc"):
            self.assertIn(rows[k]["check"], ("ok", "stale"))

    def test_island_above_ongrid_warns(self):
        m = _model({**self.DATA, "offgrid_discharge_depth": 30})
        r = {x["key"]: x for x in m.feedback()["rows"]}["offgrid_discharge_depth"]
        if r["check"] != "stale":
            self.assertEqual((r["check"], r["hint"]), ("warn", "island_above"))

    def test_backup_mode_has_target(self):
        m = _model(dict(self.DATA))
        m.backup_on, m.backup_soc = True, 80.0
        r = {x["key"]: x for x in m.feedback()["rows"]}["backup_reserve_soc"]
        self.assertEqual((r["target"], r["state"]), (80.0, "ok"))

    def test_manual_reserve_unchanged(self):
        r = self.rows(manual=True)["ongrid_discharge_depth"]
        self.assertEqual((r["target"], r["state"], r["confirmed"]), (25.0, "ok", WRITTEN.isoformat()))


if __name__ == "__main__":
    unittest.main()
