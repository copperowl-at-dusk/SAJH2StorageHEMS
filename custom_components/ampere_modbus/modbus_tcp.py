"""Eigener Modbus-TCP-Client ohne Fremdbibliothek.

Ersetzt pymodbus. Nutzt nur die Python-Standardbibliothek (asyncio, struct).

Unterstützte Funktionen (Modbus Application Protocol V1.1b3):
- 0x03 Read Holding Registers   (1..125 Register)
- 0x06 Write Single Register
- 0x10 Write Multiple Registers (1..123 Register)

Aufbau eines Telegramms (Modbus TCP):
    MBAP-Kopf (7 Byte): Transaktions-ID (2) | Protokoll-ID = 0 (2) | Länge (2) | Unit-ID (1)
    PDU: Funktionscode (1) | Daten (n)
Alle Werte Big-Endian.
"""

from __future__ import annotations

import asyncio
import struct
from typing import Sequence

FC_READ_HOLDING = 0x03
FC_WRITE_SINGLE = 0x06
FC_WRITE_MULTIPLE = 0x10

MAX_READ_COUNT = 125
MAX_WRITE_COUNT = 123
MAX_ADU_LENGTH = 260  # 7 Byte MBAP + max. 253 Byte PDU

EXCEPTION_TEXT = {
    0x01: "Illegal Function",
    0x02: "Illegal Data Address",
    0x03: "Illegal Data Value",
    0x04: "Server Device Failure",
    0x05: "Acknowledge",
    0x06: "Server Device Busy",
    0x08: "Memory Parity Error",
    0x0A: "Gateway Path Unavailable",
    0x0B: "Gateway Target Device Failed To Respond",
}


class ModbusError(Exception):
    """Basisklasse aller Modbus-Fehler."""


class ModbusConnectionError(ModbusError):
    """Verbindung fehlt, ist abgebrochen oder Zeitüberschreitung."""


class ModbusProtocolError(ModbusError):
    """Antwort passt nicht zur Anfrage (ID, Länge, Funktionscode)."""


class ModbusExceptionResponse(ModbusError):
    """Das Gerät hat mit einer Modbus-Exception geantwortet."""

    def __init__(self, function_code: int, exception_code: int) -> None:
        self.function_code = function_code
        self.exception_code = exception_code
        text = EXCEPTION_TEXT.get(exception_code, "Unknown")
        super().__init__(
            f"Modbus exception {exception_code:#04x} ({text}) "
            f"for function {function_code:#04x}"
        )


def _check_register_value(value: int) -> None:
    if not 0 <= value <= 0xFFFF:
        raise ValueError(f"Register value out of range 0..65535: {value}")


def _check_address(address: int) -> None:
    if not 0 <= address <= 0xFFFF:
        raise ValueError(f"Register address out of range 0..0xFFFF: {address}")


class ModbusTcpClient:
    """Schlanker asynchroner Modbus-TCP-Client.

    Eine Transaktion zur Zeit (interner Lock). Nach jedem Protokoll- oder
    Zeitfehler wird die Verbindung geschlossen, damit keine alten Antworten
    in die nächste Anfrage geraten.
    """

    def __init__(self, host: str, port: int = 502, timeout: float = 10.0) -> None:
        self.host = host
        self.port = int(port)
        self.timeout = float(timeout)
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._transaction_id = 0
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Verbindung
    # ------------------------------------------------------------------
    @property
    def connected(self) -> bool:
        return self._writer is not None and not self._writer.is_closing()

    async def connect(self) -> None:
        if self.connected:
            return
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port), timeout=self.timeout
            )
        except (OSError, asyncio.TimeoutError) as err:
            self._reader = self._writer = None
            raise ModbusConnectionError(
                f"Connect to {self.host}:{self.port} failed: {err}"
            ) from err

    async def close(self) -> None:
        writer = self._writer
        self._reader = self._writer = None
        if writer is None:
            return
        writer.close()
        try:
            await asyncio.wait_for(writer.wait_closed(), timeout=2.0)
        except (OSError, asyncio.TimeoutError):
            pass

    # ------------------------------------------------------------------
    # Transport
    # ------------------------------------------------------------------
    def _next_transaction_id(self) -> int:
        self._transaction_id = (self._transaction_id + 1) & 0xFFFF
        return self._transaction_id

    async def _transact(self, unit: int, pdu: bytes) -> bytes:
        """Sendet eine PDU und liefert die Antwort-PDU (ohne MBAP)."""
        if not 0 <= unit <= 0xFF:
            raise ValueError(f"Unit ID out of range 0..255: {unit}")

        async with self._lock:
            if not self.connected:
                raise ModbusConnectionError("Not connected")
            assert self._reader is not None and self._writer is not None

            tid = self._next_transaction_id()
            mbap = struct.pack(">HHHB", tid, 0, len(pdu) + 1, unit)
            try:
                self._writer.write(mbap + pdu)
                await asyncio.wait_for(self._writer.drain(), timeout=self.timeout)
                header = await asyncio.wait_for(
                    self._reader.readexactly(7), timeout=self.timeout
                )
                r_tid, r_pid, r_len, r_unit = struct.unpack(">HHHB", header)
                if r_pid != 0 or not 2 <= r_len <= MAX_ADU_LENGTH - 6:
                    raise ModbusProtocolError(
                        f"Invalid MBAP header: pid={r_pid}, len={r_len}"
                    )
                body = await asyncio.wait_for(
                    self._reader.readexactly(r_len - 1), timeout=self.timeout
                )
            except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError) as err:
                await self.close()
                raise ModbusConnectionError(f"Transport error: {err!r}") from err
            except (ModbusProtocolError, asyncio.CancelledError):
                # Abbruch mitten in der Transaktion: Antwort könnte noch im
                # Puffer liegen, daher Verbindung verwerfen.
                await self.close()
                raise

            # Wie pymodbus: Transaktions-ID 0 in der Antwort wird akzeptiert
            # (manche Gateways/Firmwares setzen sie nicht).
            if (r_tid and r_tid != tid) or r_unit != unit:
                await self.close()
                raise ModbusProtocolError(
                    f"Response mismatch: tid {r_tid}!={tid} or unit {r_unit}!={unit}"
                )

            function_code = pdu[0]
            if body[0] == function_code | 0x80:
                if len(body) < 2:
                    await self.close()
                    raise ModbusProtocolError("Truncated exception response")
                raise ModbusExceptionResponse(function_code, body[1])
            if body[0] != function_code:
                await self.close()
                raise ModbusProtocolError(
                    f"Function code mismatch: {body[0]:#04x} != {function_code:#04x}"
                )
            return body

    # ------------------------------------------------------------------
    # Funktionen
    # ------------------------------------------------------------------
    async def read_holding_registers(
        self, address: int, count: int, unit: int = 1
    ) -> list[int]:
        _check_address(address)
        if not 1 <= count <= MAX_READ_COUNT or address + count - 1 > 0xFFFF:
            raise ValueError(f"Invalid read count {count} at {address:#06x}")

        body = await self._transact(
            unit, struct.pack(">BHH", FC_READ_HOLDING, address, count)
        )
        byte_count = body[1] if len(body) > 1 else -1
        if byte_count != 2 * count or len(body) != 2 + byte_count:
            await self.close()
            raise ModbusProtocolError(
                f"Byte count mismatch: expected {2 * count}, got {byte_count}"
            )
        return list(struct.unpack(f">{count}H", body[2:]))

    async def write_register(self, address: int, value: int, unit: int = 1) -> None:
        _check_address(address)
        _check_register_value(value)
        request = struct.pack(">BHH", FC_WRITE_SINGLE, address, value)
        body = await self._transact(unit, request)
        if body != request:  # Echo der Anfrage erwartet
            await self.close()
            raise ModbusProtocolError("Write single register: echo mismatch")

    async def write_registers(
        self, address: int, values: Sequence[int], unit: int = 1
    ) -> None:
        _check_address(address)
        count = len(values)
        if not 1 <= count <= MAX_WRITE_COUNT or address + count - 1 > 0xFFFF:
            raise ValueError(f"Invalid write count {count} at {address:#06x}")
        for value in values:
            _check_register_value(value)

        request = struct.pack(
            f">BHHB{count}H", FC_WRITE_MULTIPLE, address, count, 2 * count, *values
        )
        body = await self._transact(unit, request)
        if body != struct.pack(">BHH", FC_WRITE_MULTIPLE, address, count):
            await self.close()
            raise ModbusProtocolError("Write multiple registers: echo mismatch")


# ----------------------------------------------------------------------
# Dekodierung / Kodierung (SAJ: Big-Endian, High-Word zuerst)
# ----------------------------------------------------------------------
def to_uint16(registers: Sequence[int]) -> int:
    return int(registers[0]) & 0xFFFF


def to_int16(registers: Sequence[int]) -> int:
    value = int(registers[0]) & 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def to_uint32(registers: Sequence[int]) -> int:
    return ((int(registers[0]) & 0xFFFF) << 16) | (int(registers[1]) & 0xFFFF)


def to_int32(registers: Sequence[int]) -> int:
    value = to_uint32(registers)
    return value - 0x1_0000_0000 if value & 0x8000_0000 else value


def to_string(registers: Sequence[int]) -> str:
    raw = b"".join(struct.pack(">H", int(r) & 0xFFFF) for r in registers)
    return raw.split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()


def from_int16(value: int) -> int:
    if not -0x8000 <= value <= 0x7FFF:
        raise ValueError(f"Int16 out of range: {value}")
    return value & 0xFFFF
