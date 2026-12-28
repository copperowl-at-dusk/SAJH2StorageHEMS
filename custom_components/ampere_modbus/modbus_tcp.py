"""Own Modbus TCP client without third-party libraries.

Replaces pymodbus and uses only the Python standard library (asyncio, struct).

Supported functions (Modbus Application Protocol V1.1b3):
- 0x03 Read Holding Registers   (1..125 registers)
- 0x06 Write Single Register
- 0x10 Write Multiple Registers (1..123 registers)

Frame layout (Modbus TCP):
    MBAP header (7 bytes): transaction id (2) | protocol id = 0 (2) | length (2) | unit id (1)
    PDU: function code (1) | data (n)
All values big-endian.
"""

from __future__ import annotations

import asyncio
import struct
from typing import Sequence

# Function codes.
FC_READ_HOLDING = 0x03
FC_WRITE_SINGLE = 0x06
FC_WRITE_MULTIPLE = 0x10

# Protocol limits.
MAX_READ_COUNT = 125
MAX_WRITE_COUNT = 123
MAX_ADU_LENGTH = 260  # 7 bytes MBAP + max. 253 bytes PDU

# Texts of the Modbus exception codes (for error messages).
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
    """Base class of all Modbus errors."""


class ModbusConnectionError(ModbusError):
    """No connection, connection lost, or timeout."""


class ModbusProtocolError(ModbusError):
    """Response does not match the request (id, length, function code)."""


class ModbusExceptionResponse(ModbusError):
    """The device answered with a Modbus exception."""

    def __init__(self, function_code: int, exception_code: int) -> None:
        """Keep both codes; the message names the exception in plain text."""
        self.function_code = function_code
        self.exception_code = exception_code
        text = EXCEPTION_TEXT.get(exception_code, "Unknown")
        super().__init__(
            f"Modbus exception {exception_code:#04x} ({text}) "
            f"for function {function_code:#04x}"
        )


def _check_register_value(value: int) -> None:
    """Raise ValueError unless 0 <= value <= 0xFFFF."""
    if not 0 <= value <= 0xFFFF:
        raise ValueError(f"Register value out of range 0..65535: {value}")


def _check_address(address: int) -> None:
    """Raise ValueError unless 0 <= address <= 0xFFFF."""
    if not 0 <= address <= 0xFFFF:
        raise ValueError(f"Register address out of range 0..0xFFFF: {address}")


class ModbusTcpClient:
    """Small asynchronous Modbus TCP client.

    One transaction at a time (internal lock).  After every protocol or
    timeout error the connection is closed so that no late answer ends up in
    the next request.
    """

    def __init__(self, host: str, port: int = 502, timeout: float = 10.0) -> None:
        """Store the target; the connection is opened by connect()."""
        self.host = host
        self.port = int(port)
        self.timeout = float(timeout)
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._transaction_id = 0
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------
    @property
    def connected(self) -> bool:
        """True while a usable connection exists."""
        return self._writer is not None and not self._writer.is_closing()

    async def connect(self) -> None:
        """Open the TCP connection (no-op if already connected).

        Raises:
            ModbusConnectionError: the host could not be reached in time.
        """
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
        """Close the connection; never raises."""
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
        """Next transaction id (16 bit, wraps around)."""
        self._transaction_id = (self._transaction_id + 1) & 0xFFFF
        return self._transaction_id

    async def _transact(self, unit: int, pdu: bytes) -> bytes:
        """Send one PDU and return the response PDU (without MBAP header).

        Raises:
            ModbusConnectionError: transport error or timeout (connection closed).
            ModbusProtocolError: response does not match (connection closed).
            ModbusExceptionResponse: the device rejected the request.
        """
        if not 0 <= unit <= 0xFF:
            raise ValueError(f"Unit ID out of range 0..255: {unit}")

        async with self._lock:
            if not self.connected:
                raise ModbusConnectionError("Not connected")
            assert self._reader is not None and self._writer is not None

            # Bytes already waiting before a request are an unsolicited or stale answer
            # (e.g. a late reply with transaction id 0): drop the connection instead of
            # taking them as the answer to this request.
            if len(getattr(self._reader, "_buffer", b"")) or self._reader.at_eof():
                await self.close()
                raise ModbusConnectionError("Unsolicited data before request; connection reset")

            # Build and send the frame, then read header and body.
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
                # Cancelled in the middle of a transaction: the answer may
                # still arrive later, so drop the connection.
                await self.close()
                raise

            # Like pymodbus: transaction id 0 in the answer is accepted
            # (some gateways/firmwares do not set it).
            if (r_tid and r_tid != tid) or r_unit != unit:
                await self.close()
                raise ModbusProtocolError(
                    f"Response mismatch: tid {r_tid}!={tid} or unit {r_unit}!={unit}"
                )

            # Exception response = function code with the high bit set.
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
    # Functions
    # ------------------------------------------------------------------
    async def read_holding_registers(
        self, address: int, count: int, unit: int = 1
    ) -> list[int]:
        """Read ``count`` holding registers from ``address`` (function 0x03).

        Returns:
            The register words (0..65535).

        Raises:
            ValueError: invalid address or count (1..125).
            ModbusConnectionError, ModbusProtocolError, ModbusExceptionResponse: see _transact.
        """
        _check_address(address)
        if not 1 <= count <= MAX_READ_COUNT or address + count - 1 > 0xFFFF:
            raise ValueError(f"Invalid read count {count} at {address:#06x}")

        body = await self._transact(
            unit, struct.pack(">BHH", FC_READ_HOLDING, address, count)
        )
        # The byte count must match exactly; otherwise the stream is out of sync.
        byte_count = body[1] if len(body) > 1 else -1
        if byte_count != 2 * count or len(body) != 2 + byte_count:
            await self.close()
            raise ModbusProtocolError(
                f"Byte count mismatch: expected {2 * count}, got {byte_count}"
            )
        return list(struct.unpack(f">{count}H", body[2:]))

    async def write_register(self, address: int, value: int, unit: int = 1) -> None:
        """Write one register (function 0x06); the device echoes the request.

        Raises:
            ValueError: invalid address or value.
            ModbusProtocolError: the echo does not match (connection closed).
            ModbusConnectionError, ModbusExceptionResponse: see _transact.
        """
        _check_address(address)
        _check_register_value(value)
        request = struct.pack(">BHH", FC_WRITE_SINGLE, address, value)
        body = await self._transact(unit, request)
        if body != request:  # an echo of the request is expected
            await self.close()
            raise ModbusProtocolError("Write single register: echo mismatch")

    async def write_registers(
        self, address: int, values: Sequence[int], unit: int = 1
    ) -> None:
        """Write consecutive registers (function 0x10); the device echoes address and count.

        Raises:
            ValueError: invalid address, count (1..123) or value.
            ModbusProtocolError: the echo does not match (connection closed).
            ModbusConnectionError, ModbusExceptionResponse: see _transact.
        """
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
# Decoding / encoding (SAJ: big-endian, high word first)
# ----------------------------------------------------------------------
def to_uint16(registers: Sequence[int]) -> int:
    """First register as unsigned 16 bit."""
    return int(registers[0]) & 0xFFFF


def to_int16(registers: Sequence[int]) -> int:
    """First register as signed 16 bit (two's complement)."""
    value = int(registers[0]) & 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def to_uint32(registers: Sequence[int]) -> int:
    """Two registers as unsigned 32 bit, high word first."""
    return ((int(registers[0]) & 0xFFFF) << 16) | (int(registers[1]) & 0xFFFF)


def to_int32(registers: Sequence[int]) -> int:
    """Two registers as signed 32 bit, high word first."""
    value = to_uint32(registers)
    return value - 0x1_0000_0000 if value & 0x8000_0000 else value


def to_string(registers: Sequence[int]) -> str:
    """ASCII text, two characters per register, up to the first NUL."""
    raw = b"".join(struct.pack(">H", int(r) & 0xFFFF) for r in registers)
    return raw.split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()


def from_int16(value: int) -> int:
    """Signed 16-bit value as register word."""
    if not -0x8000 <= value <= 0x7FFF:
        raise ValueError(f"Int16 out of range: {value}")
    return value & 0xFFFF
