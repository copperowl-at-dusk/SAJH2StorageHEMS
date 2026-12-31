"""Hub gegen den simulierten Wechselrichter testen, ohne Home Assistant.

Home Assistant wird durch minimale Platzhalter ersetzt.
"""

from __future__ import annotations

import asyncio
import importlib
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components"))
sys.path.insert(0, str(ROOT / "tests"))


def _install_ha_stubs() -> None:
    if "homeassistant" in sys.modules:
        return

    class DataUpdateCoordinator:
        def __class_getitem__(cls, _item):
            return cls

        def __init__(self, hass, logger, name, update_interval, update_method, **kwargs):
            self.hass = hass
            self.data = None
            self.updates = 0

        def async_set_updated_data(self, data):
            self.data = data
            self.updates += 1

    core = types.ModuleType("homeassistant.core")
    core.HomeAssistant = object
    coord = types.ModuleType("homeassistant.helpers.update_coordinator")
    coord.DataUpdateCoordinator = DataUpdateCoordinator
    sys.modules["homeassistant"] = types.ModuleType("homeassistant")
    sys.modules["homeassistant.core"] = core
    sys.modules["homeassistant.helpers"] = types.ModuleType("homeassistant.helpers")
    sys.modules["homeassistant.helpers.update_coordinator"] = coord
    import datetime as _dt
    util = types.ModuleType("homeassistant.util")
    dtmod = types.ModuleType("homeassistant.util.dt")
    dtmod.now = lambda: _dt.datetime.now().astimezone()
    util.dt = dtmod
    sys.modules["homeassistant.util"] = util
    sys.modules["homeassistant.util.dt"] = dtmod
    # Paket ampere_modbus ohne dessen __init__ (braucht echtes HA) laden
    pkg = types.ModuleType("ampere_modbus")
    pkg.__path__ = [str(ROOT / "custom_components" / "ampere_modbus")]
    sys.modules["ampere_modbus"] = pkg


_install_ha_stubs()
hub_mod = importlib.import_module("ampere_modbus.hub")
from test_modbus_tcp import FakeInverter  # noqa: E402


class HubTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        regs = {a: 0 for a in range(0xA000, 0xA012)}
        regs.update({
            0xA000: 1, 0xA001: 100, 0xA00A: 95, 0xA00B: 1,
            0xA00C: 8550,  # SOC 85.50 %
            0xA00D: 9800,  # SOH 98.00 %
            0xA00E: 5120,  # 512.0 V
            0xA00F: (-1250) & 0xFFFF,  # -12.50 A
            0xA010: 215,  # 21.5 °C
            0xA011: 412,  # Zyklen
        })
        self.inv = FakeInverter(regs, unit=2)
        await self.inv.start()
        hass = types.SimpleNamespace(is_stopping=False)
        self.hub = hub_mod.SajModbusHub(
            hass, "test", "127.0.0.1", self.inv.port, 2, 15
        )
        self.hub.READ_PACING_SECONDS = 0
        self.hub.CONNECT_SETTLE_SECONDS = 0
        self.hub.WRITE_SETTLE_SECONDS = 0

    async def asyncTearDown(self) -> None:
        await self.hub.close()
        await self.inv.stop()

    def _unlock_expert(self) -> None:
        """Set an expert password and enter it, as the expert dashboard does."""
        el = importlib.import_module("ampere_modbus.expert_lock")
        self.hub.expert_lock = el.ExpertLock(el.hash_password("geheim123", iterations=1000))
        import time
        self.assertEqual(self.hub.expert_lock.unlock("geheim123", time.monotonic()), "ok")

    async def test_implausible_expert_value_not_written(self) -> None:
        R = hub_mod.CONTROL_BY_KEY
        self.hub.write_enabled = True
        self.hub.expert_enabled = True
        self._unlock_expert()
        reg = R["mppt_voltage_high"]
        self.assertIsNotNone(reg.max)
        # value read far above the documented maximum: register most likely not used -> not written
        self.hub.data = {"mppt_voltage_high": reg.max + 1000}
        self.assertFalse(self.hub.can_write(reg))
        with self.assertRaises(hub_mod.WriteNotAllowedError):
            await self.hub.async_write_value("mppt_voltage_high", reg.max)
        self.hub.data = {"mppt_voltage_high": reg.max}
        self.assertTrue(self.hub.can_write(reg))

    async def test_offgrid_registers_never_written(self) -> None:
        self.hub.write_enabled = True
        self.hub.expert_enabled = True
        self._unlock_expert()
        self.hub.data = {"offgrid_enable": 1, "offgrid_voltage": 230.0, "offgrid_frequency": 50.0}
        for key in ("offgrid_enable", "offgrid_voltage", "offgrid_frequency"):
            self.assertFalse(self.hub.can_write(hub_mod.CONTROL_BY_KEY[key]), key)

    async def test_battery_health_block(self) -> None:
        core = importlib.import_module("ampere_modbus.core_values")
        data = await self.hub.read_core_step((core.BMS,))
        self.assertEqual(data["battery_module_count"], 1)
        self.assertEqual(data["battery_1_soc"], 85.5)
        self.assertEqual(data["battery_1_soh"], 98.0)
        self.assertEqual(data["battery_1_voltage"], 512.0)
        self.assertEqual(data["battery_1_current"], -12.5)
        self.assertEqual(data["battery_1_temperature"], 21.5)
        self.assertEqual(data["battery_1_cycles"], 412)

    async def test_extended_blocks_and_unsupported_detection(self) -> None:
        R = importlib.import_module("ampere_modbus.registers")
        # Steuerbereich und BMS-Erweiterung bereitstellen, 0xA03C (Zähler A) fehlt
        for b in R.BLOCKS:
            if b.name in ("meter_a",):
                continue
            for a in range(b.start, b.start + b.count):
                self.inv.registers.setdefault(a, 0)
        self.inv.registers[0x3647] = 1
        self.inv.registers[0x3606] = 0x0800
        self.inv.registers[0x3608] = 0x1F32
        self.inv.registers[0xA012] = 9000
        self.hub.MEDIUM_EVERY = 1
        self.hub.SLOW_EVERY = 1
        data: dict = {}
        await self.hub._read_extended_blocks(data)
        self.assertEqual(data["app_mode"], 1)
        self.assertEqual(data["charge1_start"], "08:00")
        self.assertEqual(data["charge1_days"], 0x1F)
        self.assertEqual(data["charge1_power"], 50)
        self.assertEqual(data["bms_bat2_soc"], 90.0)
        self.assertNotIn("meter_a_status", data)
        await self.hub._read_extended_blocks(data)
        self.assertIn("meter_a", self.hub._unsupported_blocks)

    async def test_write_permissions_and_readback(self) -> None:
        self.inv.registers.update({0x3647: 0, 0x3608: 0x7F64, 0x3644: 20, 0x3645: 10, 0x3646: 100, 0x366E: 0})
        self.hub.data = {"charge_upper_limit": 100, "ongrid_discharge_depth": 20, "offgrid_discharge_depth": 10}
        with self.assertRaises(hub_mod.WriteNotAllowedError):
            await self.hub.async_write_value("app_mode", 1)  # Schreiben aus
        self.hub.write_enabled = True
        self.assertEqual(await self.hub.async_write_value("app_mode", 1), 1)
        self.assertEqual(self.inv.registers[0x3647], 1)
        # Read-modify-write: nur Leistung ändern, Tage bleiben
        self.assertEqual(await self.hub.async_write_value("charge1_power", 30), 30)
        self.assertEqual(self.inv.registers[0x3608], 0x7F1E)
        self.assertEqual(self.hub.data["charge1_days"], 0x7F)
        # Plausibilitätsregel 3644H/3646H
        R = importlib.import_module("ampere_modbus.registers")
        with self.assertRaises(R.RegisterValueError):
            await self.hub.async_write_value("ongrid_discharge_depth", 98)
        # Expertenregister nur mit Expertenmodus, gesperrte nie
        with self.assertRaises(hub_mod.WriteNotAllowedError):
            await self.hub.async_write_value("pv_start_voltage", 100)
        self.hub.expert_enabled = True
        # Expert mode on but locked: the password must be entered first.
        with self.assertRaises(hub_mod.WriteNotAllowedError):
            await self.hub.async_write_value("pv_start_voltage", 100)
        self._unlock_expert()
        self.inv.registers[0x3678] = 0
        self.assertEqual(await self.hub.async_write_value("pv_start_voltage", 100), 100.0)
        with self.assertRaises(hub_mod.WriteNotAllowedError):
            await self.hub.async_write_value("pv_input_mode", 1)
        with self.assertRaises(hub_mod.WriteNotAllowedError):
            await self.hub.async_write_value("function_word_1", 0)
        self.assertEqual(self.inv.registers[0x366E], 0)

    async def test_quick_repeated_writes_coalesce(self) -> None:
        """Quick changes of one register: no value lost, only the newest written after the running write."""
        self.inv.registers.update({0x3644: 20, 0x3645: 10, 0x3646: 100})
        self.hub.data = {"charge_upper_limit": 100, "ongrid_discharge_depth": 20, "offgrid_discharge_depth": 10}
        self.hub.write_enabled = True
        self.hub.WRITE_SETTLE_SECONDS = 0.2
        written = []
        orig = self.hub._write_words

        async def spy(address, words):
            written.append((address, list(words)))
            await orig(address, words)

        self.hub._write_words = spy
        t1 = asyncio.ensure_future(self.hub.async_write_value("ongrid_discharge_depth", 30))
        await asyncio.sleep(0.05)
        self.assertTrue(self.hub.write_pending("ongrid_discharge_depth"))
        t2 = asyncio.ensure_future(self.hub.async_write_value("ongrid_discharge_depth", 35))
        t3 = asyncio.ensure_future(self.hub.async_write_value("ongrid_discharge_depth", 45))
        r1, r2, r3 = await asyncio.gather(t1, t2, t3)
        self.assertEqual((r1, r2, r3), (30, 45, 45))
        self.assertEqual([w for a, w in written if a == 0x3644], [[30], [45]])   # 35 skipped
        self.assertEqual(self.inv.registers[0x3644], 45)
        self.assertEqual(self.hub.data["ongrid_discharge_depth"], 45)
        self.assertFalse(self.hub.write_pending("ongrid_discharge_depth"))

    async def test_queued_write_error_goes_to_its_caller(self) -> None:
        """An invalid newest value fails for its caller only; the first write still stands."""
        self.inv.registers.update({0x3644: 20, 0x3645: 10, 0x3646: 100})
        self.hub.data = {"charge_upper_limit": 100, "ongrid_discharge_depth": 20, "offgrid_discharge_depth": 10}
        self.hub.write_enabled = True
        self.hub.WRITE_SETTLE_SECONDS = 0.2
        t1 = asyncio.ensure_future(self.hub.async_write_value("ongrid_discharge_depth", 30))
        await asyncio.sleep(0.05)
        t2 = asyncio.ensure_future(self.hub.async_write_value("ongrid_discharge_depth", 12))   # breaks offgrid + 5
        self.assertEqual(await t1, 30)
        with self.assertRaises(Exception):
            await t2
        self.assertEqual(self.inv.registers[0x3644], 30)

    async def test_hardening_rules(self) -> None:
        """NaN refused, SOC rule against fresh values, fault history only in expert mode, write budget."""
        self.inv.registers.update({0x3644: 30, 0x3645: 5, 0x3646: 100, 0x364D: 1100})
        # Poll data is stale: off-grid limit really is 20 on the inverter (another system changed it).
        self.hub.data = {"charge_upper_limit": 100, "ongrid_discharge_depth": 30, "offgrid_discharge_depth": 5}
        self.inv.registers[0x3645] = 20
        self.hub.write_enabled = True
        with self.assertRaises(hub_mod.RegisterValueError):
            await self.hub.async_write_value("bat_charge_power_limit", float("nan"))
        with self.assertRaises(hub_mod.RegisterValueError):
            await self.hub.async_write_value("ongrid_discharge_depth", 22)   # 22 > 20 + 5 fails with fresh values
        self.assertEqual(self.inv.registers[0x3644], 30)
        with self.assertRaises(hub_mod.WriteNotAllowedError):
            await self.hub.async_write_value("cmd_clear_faults", 1)          # history: expert only
        self.inv.registers.setdefault(0x8015, 0)
        await self.hub.async_write_value("cmd_clear_faults", 2)              # acknowledge: allowed
        self.hub.WRITE_BUDGET_HOUR = 3
        for v in (50, 60, 70):
            await self.hub.async_write_value("bat_charge_power_limit", v)
        with self.assertRaises(hub_mod.WriteNotAllowedError):
            await self.hub.async_write_value("bat_charge_power_limit", 80)
        self.assertEqual(self.inv.registers[0x364D], 700)
        # A restore (release on stop/unload) is never blocked by the budget.
        self.assertEqual(await self.hub.async_write_value("bat_charge_power_limit", 110, restore=True), 110.0)
        self.assertEqual(self.inv.registers[0x364D], 1100)

    def test_fault_history_check_takes_every_spelling_of_one(self) -> None:
        """1, 1.0, True and "01" all count as 'clear history'; 0 and text do not."""
        for v in (1, 1.0, True, "01", "1"):
            self.assertTrue(hub_mod._is_one(v), v)
        for v in (0, 2, "x", None):
            self.assertFalse(hub_mod._is_one(v), v)

    async def test_restore_works_while_home_assistant_stops(self) -> None:
        """HA is already 'stopping' when the stop event fires: restoring writes and reads must still work."""
        self.inv.registers.update({0x364D: 100})
        self.hub.data = {}
        self.hub.write_enabled = True
        self.hub.hass.is_stopping = True
        self.assertEqual(await self.hub.async_write_value("bat_charge_power_limit", 110), 110.0)
        self.assertEqual(self.inv.registers[0x364D], 1100)
        await self.hub.async_shutdown()
        with self.assertRaises(Exception):
            await self.hub.async_write_value("bat_charge_power_limit", 100)   # after shutdown: refused

    async def test_commands_are_not_merged(self) -> None:
        """Every command press is sent, even in quick succession."""
        self.inv.registers.setdefault(0x8015, 0)
        self.hub.write_enabled = True
        self.hub.expert_enabled = True
        self._unlock_expert()
        sent = []
        orig = self.hub._write_words

        async def spy(address, words):
            sent.append(words[0])
            await orig(address, words)

        self.hub._write_words = spy
        await asyncio.gather(*(self.hub.async_write_value("cmd_clear_faults", v) for v in (2, 1, 2)))
        self.assertEqual(sorted(sent), [1, 2, 2])

    async def test_write_verify_detects_foreign_overwrite(self) -> None:
        self.inv.registers[0x3647] = 0
        self.hub.write_enabled = True
        self.hub.data = {}
        original = self.inv._process

        def ignore_writes(pdu):
            if pdu[0] == 0x06:
                return pdu  # Echo, aber Wert nicht übernehmen (z. B. KiwiGrid setzt zurück)
            return original(pdu)

        self.inv._process = ignore_writes
        with self.assertRaises(hub_mod.WriteVerifyError):
            await self.hub.async_write_value("app_mode", 2)

    async def test_app_mode_3_is_never_written(self) -> None:
        # Only self-use, time mode and backup are written; the battery never feeds the grid.
        self.hub.write_enabled = True
        with self.assertRaises(Exception):
            await self.hub.async_write_value("app_mode", 3)
        self.assertNotEqual(self.inv.registers.get(0x3647), 3)

    async def test_set_time_command(self) -> None:
        from datetime import datetime
        self.hub.write_enabled = True
        self.hub.data = {}
        await self.hub.async_write_value("cmd_set_time", datetime(2026, 12, 27, 16, 45, 30))
        self.assertEqual([self.inv.registers[0x8020 + i] for i in range(4)], [2026, 0x0C1B, 0x102D, 0x1E00])

    async def test_set_time_now_is_taken_inside_lock(self) -> None:
        from datetime import datetime
        self.hub.write_enabled = True
        self.hub.data = {}
        await self.hub._io_lock.acquire()          # laufende Abfrage simulieren
        task = asyncio.ensure_future(self.hub.async_write_value("cmd_set_time", "now"))
        await asyncio.sleep(2.0)
        self.hub._io_lock.release()
        await task
        r = [self.inv.registers[0x8020 + i] for i in range(4)]
        sent = datetime(r[0], r[1] >> 8, r[1] & 0xFF, r[2] >> 8, r[2] & 0xFF, r[3] >> 8)
        self.assertLess(abs((sent - datetime.now()).total_seconds()), 1.5)

    async def test_extended_exception_keeps_socket_and_transport_error_aborts(self) -> None:
        R = importlib.import_module("ampere_modbus.registers")
        for b in R.BLOCKS:
            if b.name != "meter_a":
                for a in range(b.start, b.start + b.count):
                    self.inv.registers.setdefault(a, 0)
        self.hub.MEDIUM_EVERY = 1
        self.hub.SLOW_EVERY = 1
        connects = 0
        original = self.hub.ensure_modbus_connection

        async def counting():
            nonlocal connects
            if not (self.hub._client and self.hub._client.connected):
                connects += 1
            await original()

        self.hub.ensure_modbus_connection = counting
        data: dict = {}
        await self.hub._read_extended_blocks(data)
        self.assertEqual(connects, 1)  # Illegal Address bei meter_a schließt den Socket nicht
        # Transportfehler: Zyklus bricht nach dem ersten Fehler ab
        self.inv.mode = "silent"
        self.hub._client.timeout = 0.2
        self.hub.CONNECT_TIMEOUT_SECONDS = 0.2
        await self.hub.close()
        self.hub.READ_TIMEOUT_SECONDS = 0.3
        data2: dict = {}
        import time as _t
        t0 = _t.monotonic()
        await self.hub._read_extended_blocks(data2)
        self.assertLess(_t.monotonic() - t0, 5)
        self.assertEqual(data2, {})

    async def test_cadence_scales_with_scan_interval(self) -> None:
        hass = types.SimpleNamespace(is_stopping=False)
        h5 = hub_mod.SajModbusHub(hass, "t", "127.0.0.1", 1, 2, 5)
        h15 = hub_mod.SajModbusHub(hass, "t", "127.0.0.1", 1, 2, 15)
        self.assertEqual((h5.MEDIUM_EVERY, h5.SLOW_EVERY), (12, 60))
        self.assertEqual((h15.MEDIUM_EVERY, h15.SLOW_EVERY), (4, 20))

    async def test_slow_blocks_bounded_by_time(self) -> None:
        # Zyklen dauern länger als das Abfrageintervall: Blöcke werden trotzdem rechtzeitig gelesen
        self.hub._cycle = 7
        self.hub._force_config_read = False
        names = {b.name for b in self.hub._blocks_due()}
        self.assertNotIn("energy_2", names)
        self.hub._group_read_at["slow"] -= 400
        self.hub._group_read_at["medium"] -= 100
        names = {b.name for b in self.hub._blocks_due()}
        self.assertIn("energy_2", names)
        self.assertIn("time", names)          # Uhrzeit liegt jetzt im 60-s-Takt
        self.assertNotIn("control_1", names)  # höchstens eine langsame Gruppe je Zyklus

    async def test_clock_offset_stamped(self) -> None:
        R = importlib.import_module("ampere_modbus.registers")
        from datetime import datetime, timedelta
        t = datetime.now() - timedelta(minutes=5)
        self.inv.registers.update({0x4000: t.year, 0x4001: (t.month << 8) | t.day,
                                   0x4002: (t.hour << 8) | t.minute, 0x4003: t.second << 8})
        data = await self.hub.async_read_clock()
        self.assertAlmostEqual(data["inverter_clock_offset"], -300, delta=3)
        self.assertIn("inverter_time_read_at", data)

    async def test_full_update_cycle(self) -> None:
        R = importlib.import_module("ampere_modbus.registers")
        legacy = [(0x8F00, 29), (0x4004, 7), (0x4069, 17), (0x4095, 19), (0x40BF, 24), (0x4167, 16), (0x4031, 15)]
        for start, count in legacy + [(b.start, b.count) for b in R.BLOCKS]:
            for a in range(start, start + count):
                self.inv.registers.setdefault(a, 0)
        self.inv.registers.update({0x4031: 2300, 0x4033: 5000, 0x4038: 2310, 0x403F: 2320, 0x401B: 7})
        data = await self.hub._async_update_data()
        self.assertEqual(data["grid_frequency"], 50.0)   # bestehender Block unverändert
        self.assertIn("app_mode", data)                    # Steuerbereich beim Start gelesen
        self.assertIn("bms1_type", data)                   # statischer BMS-Infoblock
        self.assertFalse(self.hub._force_config_read)

    async def test_read_error_raises_connection_exception(self) -> None:
        with self.assertRaises(hub_mod.ConnectionException):
            await self.hub.read_holding_registers(2, 0x9000, 1, max_retries=0)


if __name__ == "__main__":
    unittest.main()
