"""Tests für den eigenen Modbus-TCP-Client.

Nur Standardbibliothek. Start:  python -m unittest discover -s tests -v
Ein kleiner simulierter Modbus-Server ersetzt den Wechselrichter.
"""

from __future__ import annotations

import asyncio
import importlib.util
import pathlib
import struct
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "modbus_tcp", ROOT / "custom_components" / "ampere_modbus" / "modbus_tcp.py"
)
mb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mb)


class FakeInverter:
    """Simulierter Modbus-TCP-Server mit Holding-Registern."""

    def __init__(self, registers: dict[int, int], unit: int = 2) -> None:
        self.registers = dict(registers)
        self.unit = unit
        self.mode = "ok"  # ok | wrong_tid | silent | exception
        self.server: asyncio.base_events.Server | None = None
        self.port = 0

    async def start(self) -> None:
        self.server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        assert self.server
        self.server.close()
        await self.server.wait_closed()

    async def _handle(self, reader, writer) -> None:
        try:
            while True:
                header = await reader.readexactly(7)
                tid, _pid, length, unit = struct.unpack(">HHHB", header)
                pdu = await reader.readexactly(length - 1)
                if self.mode == "silent":
                    continue
                reply = self._process(pdu)
                if self.mode == "wrong_tid":
                    tid = (tid + 1) & 0xFFFF
                frame = struct.pack(">HHHB", tid, 0, len(reply) + 1, unit) + reply
                if self.mode == "double_tid0":
                    # Answer, then an unsolicited stale frame with transaction id 0 (forged values).
                    fake = self._process(pdu)
                    fake = fake[:2] + b"\xbe\xef" * ((len(fake) - 2) // 2)
                    frame += struct.pack(">HHHB", 0, 0, len(fake) + 1, unit) + fake
                writer.write(frame)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    def _process(self, pdu: bytes) -> bytes:
        fc = pdu[0]
        if self.mode == "exception":
            return bytes([fc | 0x80, 0x02])
        if fc == 0x03:
            addr, count = struct.unpack(">HH", pdu[1:5])
            if any(a not in self.registers for a in range(addr, addr + count)):
                return bytes([fc | 0x80, 0x02])
            values = [self.registers[a] for a in range(addr, addr + count)]
            return struct.pack(f">BB{count}H", fc, 2 * count, *values)
        if fc == 0x06:
            addr, value = struct.unpack(">HH", pdu[1:5])
            self.registers[addr] = value
            return pdu
        if fc == 0x10:
            addr, count, _bc = struct.unpack(">HHB", pdu[1:6])
            values = struct.unpack(f">{count}H", pdu[6 : 6 + 2 * count])
            for i, v in enumerate(values):
                self.registers[addr + i] = v
            return struct.pack(">BHH", fc, addr, count)
        return bytes([fc | 0x80, 0x01])


class ModbusClientTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        regs = {0xA000 + i: i for i in range(0x12)}
        regs[0x3647] = 0
        self.inv = FakeInverter(regs)
        await self.inv.start()
        self.client = mb.ModbusTcpClient("127.0.0.1", self.inv.port, timeout=1.0)
        await self.client.connect()

    async def asyncTearDown(self) -> None:
        await self.client.close()
        await self.inv.stop()

    async def test_read(self) -> None:
        values = await self.client.read_holding_registers(0xA000, 0x12, unit=2)
        self.assertEqual(values, list(range(0x12)))

    async def test_write_single_and_read_back(self) -> None:
        await self.client.write_register(0x3647, 3, unit=2)
        self.assertEqual(await self.client.read_holding_registers(0x3647, 1, unit=2), [3])

    async def test_write_multiple(self) -> None:
        await self.client.write_registers(0x3606, [0x0800, 0x0A00], unit=2)
        self.assertEqual(self.inv.registers[0x3606], 0x0800)
        self.assertEqual(self.inv.registers[0x3607], 0x0A00)

    async def test_exception_response(self) -> None:
        with self.assertRaises(mb.ModbusExceptionResponse) as ctx:
            await self.client.read_holding_registers(0x9999, 1, unit=2)
        self.assertEqual(ctx.exception.exception_code, 0x02)
        self.assertTrue(self.client.connected)  # Exception ist kein Transportfehler

    async def test_wrong_transaction_id_closes_connection(self) -> None:
        self.inv.mode = "wrong_tid"
        with self.assertRaises(mb.ModbusProtocolError):
            await self.client.read_holding_registers(0xA000, 1, unit=2)
        self.assertFalse(self.client.connected)

    async def test_timeout(self) -> None:
        self.inv.mode = "silent"
        with self.assertRaises(mb.ModbusConnectionError):
            await self.client.read_holding_registers(0xA000, 1, unit=2)
        self.assertFalse(self.client.connected)

    async def test_cancel_closes_connection(self) -> None:
        self.inv.mode = "silent"
        task = asyncio.create_task(self.client.read_holding_registers(0xA000, 1, unit=2))
        await asyncio.sleep(0.1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertFalse(self.client.connected)

    async def test_input_validation(self) -> None:
        with self.assertRaises(ValueError):
            await self.client.read_holding_registers(0xA000, 126)
        with self.assertRaises(ValueError):
            await self.client.write_register(0x3647, 70000)

    async def test_stale_frame_is_not_taken_as_answer(self) -> None:
        """A stale tid-0 frame waiting in the buffer must not answer the next request."""
        self.inv.mode = "double_tid0"
        first = await self.client.read_holding_registers(0xA000, 2, unit=2)
        self.inv.mode = "ok"
        await asyncio.sleep(0.05)
        with self.assertRaises(mb.ModbusConnectionError):
            await self.client.read_holding_registers(0xA000, 2, unit=2)
        self.assertNotEqual(first, [0xBEEF, 0xBEEF])

    async def test_connect_refused(self) -> None:
        c = mb.ModbusTcpClient("127.0.0.1", 1, timeout=0.5)
        with self.assertRaises(mb.ModbusConnectionError):
            await c.connect()


class DecodeTest(unittest.TestCase):
    def test_decoders(self) -> None:
        self.assertEqual(mb.to_int16([0xFFFF]), -1)
        self.assertEqual(mb.to_int16([0x7FFF]), 32767)
        self.assertEqual(mb.to_uint32([0x0001, 0x0002]), 0x00010002)
        self.assertEqual(mb.to_int32([0xFFFF, 0xFFFE]), -2)
        self.assertEqual(mb.to_string([0x4853, 0x3200, 0x0000]), "HS2")
        self.assertEqual(mb.from_int16(-1), 0xFFFF)


if __name__ == "__main__":
    unittest.main()
