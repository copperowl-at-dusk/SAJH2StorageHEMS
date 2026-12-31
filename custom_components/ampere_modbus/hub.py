"""SAJ Modbus hub: polling, extended register blocks and all writes.

The hub is a DataUpdateCoordinator.  Every poll first reads the main values
(core_values.py) in the proven blocks of earlier versions (KiwiGrid coexistence), then the extended
blocks of registers.py staggered by cycle and bounded by time.  Writes and
polls never run at the same time (``_io_lock``); every write is range
checked, uses read-modify-write for shared registers and is read back.
"""

import asyncio
import math
import logging
import time
from datetime import datetime, timezone
from datetime import timedelta
from typing import Any, Callable, List, Optional

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import core_values
from .modbus_tcp import (
    ModbusConnectionError as ConnectionException,
    ModbusError as ModbusIOException,
    ModbusExceptionResponse,
    ModbusTcpClient,
)

from .i18n import language_of, t, tagged
from .registers import (
    BLOCKS,
    CONTROL_BY_KEY,
    Block,
    Reg,
    RegisterValueError,
    SOC_RULE_KEYS,
    SOC_RULE_START,
    STATUS,
    check_soc_rules,
    decode_block,
    decode_reg,
    encode_reg,
)

_LOGGER = logging.getLogger(__name__)


def _is_one(value: Any) -> bool:
    """True for every spelling of 1 (1, 1.0, True, "01"); used for the fault-history command."""
    try:
        return float(value) == 1.0
    except (TypeError, ValueError):
        return False


class WriteNotAllowedError(Exception):
    """Writing is not allowed for this register or in this configuration."""


class WriteVerifyError(Exception):
    """Reading back after the write returned a different value."""


class SajModbusHub(DataUpdateCoordinator[dict]):
    """Modbus hub for SAJ H2 / HS2 storage systems.

    Hardening measures implemented:
    - one Modbus transaction at a time
    - conservative chunk size
    - pacing between Modbus requests
    - hard reconnect after I/O errors, timeouts and cancelled transactions
    - partial update cycle: a failed optional block no longer invalidates all data
    - cached last-good values are kept during temporary communication faults
    - clean shutdown support through async_shutdown()/close()
    """

    # SAJ Modbus TCP tends to be more stable with smaller reads than the
    # Modbus theoretical 125-register maximum. 30 keeps payloads small enough
    # to avoid observed transaction mixups on weak TCP/RS485 bridges or busy WRs.
    MAX_REGISTERS_PER_READ = 30

    # Short delay between requests. Important when KiwiGrid/other clients also
    # access the inverter and when the inverter's Modbus TCP stack is slow.
    READ_PACING_SECONDS = 0.20

    CONNECT_TIMEOUT_SECONDS = 10.0
    CONNECT_SETTLE_SECONDS = 0.60
    READ_TIMEOUT_SECONDS = 15.0
    UPDATE_TIMEOUT_SECONDS = 90.0
    CLOSE_TIMEOUT_SECONDS = 5.0

    INITIAL_FAILURE_COOLDOWN_SECONDS = 120
    MAX_FAILURE_COOLDOWN_SECONDS = 300

    def __init__(
        self,
        hass: HomeAssistant,
        name: str,
        host: str,
        port: int,
        unit: int,
        scan_interval: int,
        write_enabled: bool = False,
        expert_enabled: bool = False,
        extended_read: bool = True,
        config_entry: Any = None,
        expert_hash: Optional[str] = None,
    ):
        """Set up polling; nothing is read until the first refresh.

        Args:
            write_enabled: allow writing operation registers.
            expert_enabled: also allow expert registers (requires write_enabled and an unlock
                with the expert password, see expert_lock.py).
            expert_hash: stored hash of the expert password.
            extended_read: read the complete register table besides the main values.
        """
        coordinator_kwargs: dict[str, Any] = {}
        if config_entry is not None:
            # HA expects the config entry explicitly (required from HA 2026.8)
            coordinator_kwargs["config_entry"] = config_entry
        super().__init__(
            hass,
            _LOGGER,
            **coordinator_kwargs,
            name=name,
            update_interval=timedelta(seconds=scan_interval),
            update_method=self._async_update_data,
        )
        self._host = host
        self._port = port
        self._unit = unit

        self._client: Optional[ModbusTcpClient] = None
        self._closing = False
        self._stopping = False

        # One lock for the connection lifecycle and one for the actual Modbus
        # transaction stream. Do not use threading.Lock in async code.
        self._connection_lock = asyncio.Lock()
        self._read_lock = asyncio.Lock()

        self._inverter_data: dict = {}
        self.data: dict = {}
        self._suspend_until: float = 0.0
        self._failure_count: int = 0
        self._last_good_grid_ac_data: dict = {}

        # Extension: complete register table (registers.py)
        self.write_enabled = bool(write_enabled)
        self.expert_enabled = bool(expert_enabled)
        # Expert registers are writable only while the expert password has unlocked them.
        from .expert_lock import ExpertLock, GridConfirm
        self.expert_lock = ExpertLock(expert_hash if self.expert_enabled else None)
        self.grid_confirm = GridConfirm()
        self.extended_read = bool(extended_read)
        self._io_lock = asyncio.Lock()  # update cycle and writes never at the same time
        self._cycle: int = 0
        self._block_exceptions: dict[str, int] = {}
        self._unsupported_blocks: set[str] = set()
        self._static_done: set[str] = set()
        self._force_config_read = True
        self._last_setting_sn: Optional[int] = None
        self._raw_words: dict[int, int] = {}  # last raw words of the control area
        interval = max(1.0, float(scan_interval))
        self.MEDIUM_EVERY = max(1, round(self.MEDIUM_SECONDS / interval))
        self.SLOW_EVERY = max(self.MEDIUM_EVERY, round(self.SLOW_SECONDS / interval))
        # Time-based lower bound: if a cycle takes longer than the polling
        # interval (pauses for KiwiGrid coexistence), blocks are still read at
        # the latest after interval × 1.2.
        _t0 = time.monotonic()
        # Recent write times per register (write budget) and the registers already warned about.
        self._write_times: dict[str, list[float]] = {}
        # Last write per register that the inverter confirmed by read-back: key -> (UTC time, value).
        self.confirmed_writes: dict[str, tuple[datetime, Any]] = {}
        self._budget_warned: set[str] = set()
        # Writes in progress per register key (coalescing, see async_write_value).
        self._write_active: set[str] = set()
        self._write_restore: set[str] = set()  # keys whose running write is a restore (no budget)
        self._write_next: dict[str, Any] = {}
        self._write_waiters: dict[str, asyncio.Future] = {}
        self.config_read_at = None   # last complete read of the settings blocks (UTC)
        self._group_read_at: dict[str, float] = {g: _t0 for g in ("static", "medium", "slow", "config")}

    def _create_client(self) -> ModbusTcpClient:
        """Create a new Modbus TCP client instance (own implementation)."""
        return ModbusTcpClient(
            host=self._host,
            port=int(self._port),
            timeout=self.CONNECT_TIMEOUT_SECONDS,
        )

    async def _safe_close(self) -> bool:
        """Safely close and discard the current Modbus client."""
        client = self._client
        self._client = None

        if not client:
            return True

        try:
            await client.close()
            # As before: short pause after closing so that the SAJ TCP stack
            # (shared with KiwiGrid) reliably frees the socket.
            await asyncio.sleep(0.20)
            return not client.connected

        except Exception as e:
            _LOGGER.warning("Error during safe Modbus close: %s", e, exc_info=True)
            return False

    async def close(self) -> None:
        """Close the Modbus connection with bounded runtime."""
        if self._closing:
            return

        self._closing = True
        try:
            async with asyncio.timeout(self.CLOSE_TIMEOUT_SECONDS):
                async with self._connection_lock:
                    await self._safe_close()
        except (asyncio.TimeoutError, Exception) as e:
            _LOGGER.warning("Error during Modbus close: %s", e, exc_info=True)
        finally:
            self._closing = False

    async def async_shutdown(self) -> None:
        """Signal shutdown and close the Modbus client.

        Call this from the integration's async_unload_entry if available.
        """
        self._stopping = True
        await self.close()

    def _is_stopping(self) -> bool:
        """Return whether Home Assistant or this hub is stopping (polling stops then).

        Reads and writes themselves are only blocked by the hub's own flag
        (set in async_shutdown): Home Assistant enters its stopping state
        before it fires EVENT_HOMEASSISTANT_STOP, and the controllers must
        still restore the inverter settings in their stop handlers.
        """
        return self._stopping or getattr(self.hass, "is_stopping", False)

    async def ensure_modbus_connection(self) -> None:
        """Ensure that the Modbus TCP connection is established."""
        if self._stopping:
            raise ConnectionException(
                "Home Assistant is stopping; Modbus connection skipped."
            )

        async with self._connection_lock:
            if self._client and self._client.connected:
                return

            await self._safe_close()
            self._client = self._create_client()

            try:
                await asyncio.wait_for(
                    self._client.connect(), timeout=self.CONNECT_TIMEOUT_SECONDS
                )
                await asyncio.sleep(self.CONNECT_SETTLE_SECONDS)

                if not self._client.connected:
                    raise ConnectionException(
                        "Modbus client did not report connected state."
                    )

                _LOGGER.info(
                    "Successfully connected to Modbus server %s:%s.",
                    self._host,
                    self._port,
                )

            except asyncio.CancelledError:
                await self._safe_close()
                raise

            except Exception as e:
                await self._safe_close()
                await asyncio.sleep(0.20)
                _LOGGER.warning(
                    "Error during Modbus connection attempt: %s", e, exc_info=True
                )
                raise ConnectionException("Failed to connect to Modbus server.") from e

    async def _reset_connection_after_error(self) -> None:
        """Close connection after protocol or transport errors."""
        async with self._connection_lock:
            await self._safe_close()

    async def _read_holding_registers_single(
        self,
        unit: int,
        address: int,
        count: int,
        max_retries: int = 1,
        base_delay: float = 0.75,
        reset_on_exception: bool = True,
    ) -> List[int]:
        """Read one Modbus holding-register block.

        Retries are intentionally conservative. A failed transaction closes the
        socket before the next attempt so that stale transaction IDs or buffered
        frames do not contaminate the following read.
        """
        if count <= 0:
            return []

        last_error: Optional[BaseException] = None
        attempts = max(1, max_retries + 1)

        for attempt in range(1, attempts + 1):
            if self._stopping:
                raise ConnectionException("Home Assistant is stopping; read cancelled.")

            try:
                await self.ensure_modbus_connection()

                async with self._read_lock:
                    if not self._client or not self._client.connected:
                        raise ConnectionException(
                            "Modbus client is not connected before read."
                        )

                    async with asyncio.timeout(self.READ_TIMEOUT_SECONDS):
                        registers = await self._client.read_holding_registers(
                            address=address,
                            count=count,
                            unit=unit,
                        )

                if len(registers) != count:
                    raise ModbusIOException(
                        f"Register length mismatch at address {hex(address)}: "
                        f"expected {count}, got {len(registers)}"
                    )

                await asyncio.sleep(self.READ_PACING_SECONDS)
                return registers

            except asyncio.CancelledError:
                await self._reset_connection_after_error()
                raise

            except (
                ModbusIOException,
                ConnectionException,
                AttributeError,
                asyncio.TimeoutError,
            ) as e:
                last_error = e
                # Extended blocks (reset_on_exception=False) log at debug level only,
                # so the number of warnings stays comparable with the previous version.
                (_LOGGER.warning if reset_on_exception else _LOGGER.debug)(
                    "Modbus read attempt %s/%s failed at address %s (count %s): %s [%s]",
                    attempt,
                    attempts,
                    hex(address),
                    count,
                    e,
                    type(e).__name__,
                )
                # An exception response of the device (e.g. Illegal Data Address) is
                # no transport error; for the extended blocks the socket stays open.
                if reset_on_exception or not isinstance(e, ModbusExceptionResponse):
                    await self._reset_connection_after_error()

                if attempt < attempts and not self._stopping:
                    await asyncio.sleep(base_delay * attempt)
                    continue

                break

        raise ConnectionException(
            f"Read operation failed for address {hex(address)}, count {count}"
        ) from last_error

    async def read_holding_registers(
        self,
        unit: int,
        address: int,
        count: int,
        max_retries: int = 1,
        base_delay: float = 0.75,
        reset_on_exception: bool = True,
    ) -> List[int]:
        """Read Modbus holding registers with conservative chunking."""
        if count <= 0:
            return []

        all_registers: List[int] = []
        offset = 0

        while offset < count:
            chunk_address = address + offset
            chunk_count = min(self.MAX_REGISTERS_PER_READ, count - offset)

            chunk = await self._read_holding_registers_single(
                unit=unit,
                address=chunk_address,
                count=chunk_count,
                max_retries=max_retries,
                base_delay=base_delay,
                reset_on_exception=reset_on_exception,
            )

            all_registers.extend(chunk)
            offset += chunk_count

        return all_registers

    async def _run_read_block(
        self,
        block_name: str,
        read_func: Callable[[], Any],
        target: dict,
        required: bool = False,
    ) -> bool:
        """Run one read block and merge its data.

        Optional blocks are allowed to fail. Existing/cached values are kept so
        that one bad register block does not invalidate the full Home Assistant
        update cycle.
        """
        try:
            result = await read_func()
            if result:
                target.update(result)
            return True
        except Exception as e:
            log = _LOGGER.error if required else _LOGGER.warning
            log(
                "Modbus read block '%s' failed%s: %s",
                block_name,
                " (required)" if required else "",
                e,
                exc_info=True,
            )
            return False

    # ------------------------------------------------------------------
    # Extended registers (registers.py)
    # ------------------------------------------------------------------
    # Cadence of the extended blocks in seconds; the cycles follow from the
    # polling interval (at 5 s: every 12 or 60 cycles).
    MEDIUM_SECONDS = 60
    SLOW_SECONDS = 300
    MEDIUM_EVERY = 4
    SLOW_EVERY = 20
    UNSUPPORTED_AFTER = 2  # Illegal Data Address answers in a row -> switch the block off
    WRITE_SETTLE_SECONDS = 0.5   # wait before reading back a write
    EXTENDED_BUDGET_SECONDS = 40.0  # own time budget, never endangers the core cycle

    def _group_overdue(self, group: str, now: float) -> bool:
        """True if a slow group has not been read for its cadence × 1.2."""
        seconds = self.MEDIUM_SECONDS if group == "medium" else self.SLOW_SECONDS
        return now - self._group_read_at.get(group, now) >= seconds * 1.2

    def _blocks_due(self) -> list[Block]:
        """Return the extended blocks due in this cycle (staggered by cycle, bounded by time)."""
        c = self._cycle
        now = time.monotonic()
        # catch up at most one of the slow groups per cycle (staggering)
        late = next((g for g in ("config", "slow", "static") if self._group_overdue(g, now)), None)
        due: list[Block] = []
        for block in BLOCKS:
            if block.name in self._unsupported_blocks:
                continue
            g = block.group
            if g == "static" and block.name not in self._static_done and (
                    c % self.SLOW_EVERY == 1 % self.SLOW_EVERY or late == "static"):
                due.append(block)
            elif g == "medium" and (c % self.MEDIUM_EVERY == 2 % self.MEDIUM_EVERY or self._group_overdue("medium", now)):
                due.append(block)
            elif g == "slow" and (c % self.SLOW_EVERY == 3 % self.SLOW_EVERY or late == "slow"):
                due.append(block)
            elif g == "config" and (self._force_config_read or c % self.SLOW_EVERY == 13 % self.SLOW_EVERY
                                    or late == "config"):
                due.append(block)
        for g in {b.group for b in due}:
            self._group_read_at[g] = now
        return due

    def _stamp_clock(self, target: dict) -> None:
        """Record the inverter clock offset at the moment of reading."""
        raw = target.get("inverter_time")
        if not raw:
            return
        now = dt_util.now()
        try:
            inv = datetime.fromisoformat(str(raw))
        except ValueError:
            return
        target["inverter_clock_offset"] = round((inv - now.replace(tzinfo=None, microsecond=0)).total_seconds())
        target["inverter_time_read_at"] = now.isoformat(timespec="seconds")

    async def async_read_clock(self) -> dict:
        """Read the inverter clock now (0x4000, 4 registers)."""
        reg = next(r for r in STATUS if r.key == "inverter_time")
        async with self._io_lock:
            try:
                words = await self.read_holding_registers(self._unit, reg.address, reg.length, max_retries=1)
            finally:
                await self.close()
        data = dict(self.data or {})
        data["inverter_time"] = decode_reg(reg, words)
        self._stamp_clock(data)
        self.async_set_updated_data(data)
        return data

    async def _read_block(self, block: Block) -> dict:
        """Read one extended block (no retry, socket kept on exception answers) and decode it."""
        words = await self.read_holding_registers(
            self._unit, block.start, block.count, max_retries=0, reset_on_exception=False
        )
        if block.group == "config":
            for i, w in enumerate(words):
                self._raw_words[block.start + i] = w
        return decode_block(block, words)

    async def _read_extended_blocks(self, target: dict) -> None:
        """Read the extended blocks that are due. Never fails the update cycle."""
        self._cycle += 1
        due = self._blocks_due()
        config_ok = True
        for block in due:
            if self._is_stopping():
                return
            try:
                values = await self._read_block(block)
            except ConnectionException as err:
                cause = err.__cause__
                if isinstance(cause, ModbusExceptionResponse) and cause.exception_code == 0x02:
                    n = self._block_exceptions.get(block.name, 0) + 1
                    self._block_exceptions[block.name] = n
                    if n >= self.UNSUPPORTED_AFTER:
                        self._unsupported_blocks.add(block.name)
                        _LOGGER.info(
                            "Register block %s (0x%04X, %s) not supported by this device; "
                            "disabled until reload.", block.name, block.start, block.count,
                        )
                    if block.group == "config":
                        config_ok = False
                    continue
                # transport error: skip the rest of this cycle, do not reconnect again
                _LOGGER.debug("Extended block %s failed, skipping remaining blocks this cycle: %s", block.name, err)
                if block.group == "config":
                    config_ok = False
                break
            self._block_exceptions.pop(block.name, None)
            target.update(values)
            if "inverter_time" in values:
                self._stamp_clock(target)
            if block.group == "static":
                self._static_done.add(block.name)

        if any(b.group == "config" for b in due) and config_ok:
            self._force_config_read = False
            # Wall-clock time of the last complete read of the settings (shown in the reserve feedback).
            self.config_read_at = datetime.now(timezone.utc)

        sn = target.get("setting_record_sn")
        if isinstance(sn, int):
            if self._last_setting_sn is not None and sn != self._last_setting_sn:
                _LOGGER.debug("Inverter settings changed (counter %s -> %s); re-reading control block.",
                              self._last_setting_sn, sn)
                self._force_config_read = True
            self._last_setting_sn = sn

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------
    def can_write(self, reg: Reg) -> bool:
        """True if writing this register is possible now (tier op, or expert while expert mode is unlocked)."""
        if not self.write_enabled or not reg.writable:
            return False
        if reg.tier == "expert" and not self.plausible(reg):
            return False
        return reg.tier == "op" or (reg.tier == "expert" and self.expert_unlocked)

    # Registers that only make sense together: if one reads implausible, none of them is written.
    PLAUSIBLE_GROUPS = (("offgrid_enable", "offgrid_voltage", "offgrid_frequency"),)

    def _in_range(self, reg: Reg) -> bool:
        value = (self.data or {}).get(reg.key)
        if not isinstance(value, (int, float)):
            return True                      # not read yet / not numeric: decided elsewhere
        if reg.min is not None and value < reg.min - 1e-9:
            return False
        if reg.max is not None and value > reg.max + 1e-9:
            return False
        return True

    def plausible(self, reg: Reg) -> bool:
        """False if the inverter reports a value outside the documented range for this register (or its group).

        A value such as 0 V for the off-grid voltage (documented 220–240 V) means the register is most
        likely not used by this model or firmware; writing it could have an undocumented effect.
        """
        if not self._in_range(reg):
            return False
        for group in self.PLAUSIBLE_GROUPS:
            if reg.key in group:
                return all(self._in_range(CONTROL_BY_KEY[k]) for k in group if k in CONTROL_BY_KEY)
        return True

    @property
    def expert_unlocked(self) -> bool:
        """Expert mode on and unlocked with the password (for UNLOCK_MINUTES)."""
        return self.expert_enabled and self.expert_lock.unlocked(time.monotonic())

    async def _write_words(self, address: int, words: list[int]) -> None:
        """Send words to consecutive registers (single or multiple write)."""
        await self.ensure_modbus_connection()
        async with self._read_lock:
            if not self._client or not self._client.connected:
                raise ConnectionException("Modbus client is not connected before write.")
            async with asyncio.timeout(self.READ_TIMEOUT_SECONDS):
                if len(words) == 1:
                    await self._client.write_register(address, words[0], unit=self._unit)
                else:
                    await self._client.write_registers(address, words, unit=self._unit)
        await asyncio.sleep(self.READ_PACING_SECONDS)

    async def async_read_values(self, keys: list[str]) -> dict[str, Any]:
        """Read single control registers fresh, serialised with polling and writes.

        Used before decisions that must not rely on the slowly polled config block.
        """
        out: dict[str, Any] = {}
        async with self._io_lock:
            try:
                for key in keys:
                    reg = CONTROL_BY_KEY[key]
                    words = await self.read_holding_registers(self._unit, reg.address, reg.length, max_retries=1)
                    if len(words) < reg.length:
                        raise ModbusIOException(f"{key}: short read")
                    out[key] = decode_reg(reg, words)
            finally:
                await self.close()
        data = dict(self.data or {})
        data.update(out)
        self.data = data
        return out

    # Writes per register: at most this many per hour and per day (all sources together).
    WRITE_BUDGET_HOUR = 20
    WRITE_BUDGET_DAY = 150

    def _check_write_budget(self, key: str, reg, lang: str) -> None:
        """Refuse a write when the register was written too often (a loop somewhere)."""
        now = time.monotonic()
        times = [t for t in self._write_times.get(key, []) if now - t < 86400]
        self._write_times[key] = times
        per_hour = sum(1 for t in times if now - t < 3600)
        if per_hour >= self.WRITE_BUDGET_HOUR or len(times) >= self.WRITE_BUDGET_DAY:
            if key not in self._budget_warned:
                self._budget_warned.add(key)
                _LOGGER.warning("Write budget of %s reached (%s in the last hour, %s today): writes paused",
                                key, per_hour, len(times))
            raise tagged(WriteNotAllowedError, lang, "write_budget", name=reg.name,
                         hour=self.WRITE_BUDGET_HOUR, day=self.WRITE_BUDGET_DAY)
        self._budget_warned.discard(key)

    def _note_write(self, key: str) -> None:
        """Count one write of a register for the budget."""
        self._write_times.setdefault(key, []).append(time.monotonic())

    def write_pending(self, key: str) -> bool:
        """True while a write of this register is running or queued (callers skip comparisons then)."""
        return key in self._write_active

    async def async_write_value(self, key: str, value: Any, user_id: Optional[str] = None,
                                restore: bool = False) -> Any:
        """Write one register value; quick repeated changes of the same register are coalesced.

        While a write of ``key`` runs, a newer value is not dropped and not queued
        behind every intermediate value: only the newest one is written right after
        the running write ("latest wins").  Callers that joined wait for the write
        of the value that followed them and get its result or error.  Different
        registers are written in call order as before.

        ``restore=True`` marks a write that puts the inverter back to its own
        setting (release on stop, unload or switch-off); it is counted but never
        blocked by the write budget, so a used-up budget cannot leave a window
        or a charge brake active.
        """
        reg = CONTROL_BY_KEY.get(key)
        # Commands (write-only registers) are never merged: every press is sent.
        if reg is not None and reg.access == "W":
            return await self._async_write_value_once(key, value, user_id=user_id)
        if restore:
            self._write_restore.add(key)
        if key in self._write_active:
            self._write_next[key] = (value, user_id)
            fut = self._write_waiters.get(key)
            if fut is None or fut.done():
                fut = asyncio.get_running_loop().create_future()
                self._write_waiters[key] = fut
            return await asyncio.shield(fut)
        self._write_active.add(key)
        first_error: Optional[BaseException] = None
        result: Any = None
        try:
            try:
                result = await self._async_write_value_once(key, value, user_id=user_id,
                                                            restore=key in self._write_restore)
            except Exception as err:  # noqa: BLE001 - re-raised below after the queued value
                first_error = err
            # Values that arrived during the write: write only the newest one.
            while key in self._write_next:
                newest, newest_user = self._write_next.pop(key)
                fut = self._write_waiters.pop(key, None)
                try:
                    res = await self._async_write_value_once(key, newest, user_id=newest_user,
                                                             restore=key in self._write_restore)
                    if fut is not None and not fut.done():
                        fut.set_result(res)
                except Exception as err:  # noqa: BLE001 - goes to the caller of that value
                    if fut is not None and not fut.done():
                        fut.set_exception(err)
                except BaseException:
                    # Cancelled while writing the queued value: its caller must not wait for ever.
                    if fut is not None and not fut.done():
                        fut.set_exception(WriteNotAllowedError(f"Write of {key} was cancelled"))
                    raise
        finally:
            self._write_active.discard(key)
            self._write_restore.discard(key)
            self._write_next.pop(key, None)
            fut = self._write_waiters.pop(key, None)
            if fut is not None and not fut.done():
                fut.set_exception(WriteNotAllowedError(f"Write of {key} was cancelled"))
        if first_error is not None:
            raise first_error
        return result

    async def _async_write_value_once(self, key: str, value: Any, user_id: Optional[str] = None,
                                      restore: bool = False) -> Any:
        """Write one register value with range check, read-modify-write and read-back.

        Args:
            key: register key of registers.CONTROL_BY_KEY.
            value: value in engineering units ("now" for cmd_set_time).

        Returns:
            The value read back from the inverter (the written value for write-only commands).

        Raises:
            WriteNotAllowedError: writing disabled, expert/locked register or communication paused.
            RegisterValueError: value out of range or breaks the SOC protective rules.
            WriteVerifyError: the value read back differs from the written one.
            ModbusError: transport or protocol error.
        """
        # Messages follow the Home Assistant system language.
        lang = language_of(self.hass)
        reg = CONTROL_BY_KEY.get(key)
        if reg is None:
            raise WriteNotAllowedError(f"Unknown register key {key}")
        if not self.can_write(reg):
            if not self.write_enabled:
                raise tagged(WriteNotAllowedError, lang, "write_disabled")
            if reg.tier == "expert" and not self.plausible(reg):
                raise tagged(WriteNotAllowedError, lang, "register_implausible", name=reg.name,
                             value=(self.data or {}).get(reg.key))
            if reg.tier == "expert":
                if self.expert_enabled:
                    raise tagged(WriteNotAllowedError, lang, "expert_locked", name=reg.name)
                raise tagged(WriteNotAllowedError, lang, "expert_only", name=reg.name)
            raise tagged(WriteNotAllowedError, lang, "register_locked", name=reg.name,
                         note=reg.note or t(lang, "not_released"))

        # Clearing the fault history erases evidence: expert mode only (acknowledging the current fault stays allowed).
        if key == "cmd_clear_faults" and _is_one(value) and not self.expert_unlocked:
            raise tagged(WriteNotAllowedError, lang, "expert_only", name=f"{reg.name} (history)")
        if asyncio.get_running_loop().time() < self._suspend_until:
            raise tagged(WriteNotAllowedError, lang, "comm_paused")
        # Numbers must be finite (NaN passes Home Assistant's range check).
        if isinstance(value, float) and not math.isfinite(value):
            raise tagged(RegisterValueError, lang, "value_not_finite", name=reg.name)
        # Write budget per register: protects the inverter's memory against loops.
        if reg.access != "W" and not restore:
            self._check_write_budget(key, reg, lang)

        async with self._io_lock:
            try:
                # Protective rules between the three state-of-charge limits, checked
                # against values read fresh under the lock (not against old poll data).
                if key in SOC_RULE_KEYS:
                    words = await self.read_holding_registers(self._unit, SOC_RULE_START, 3, max_retries=1)
                    fresh = {k: float(w) for k, w in zip(("ongrid_discharge_depth", "offgrid_discharge_depth",
                                                          "charge_upper_limit"), words)}
                    rule_error = check_soc_rules(key, float(value), {**(self.data or {}), **fresh})
                    if rule_error:
                        raise tagged(RegisterValueError, lang, rule_error[0], **rule_error[1])
                current = None
                if reg.dtype in ("hi", "lo"):
                    # read-modify-write: keep the other byte (weekdays or power)
                    current = (await self.read_holding_registers(self._unit, reg.address, 1, max_retries=1))[0]
                if key == "cmd_set_time" and value == "now":
                    # Take the time only here: waiting for the running poll
                    # (KiwiGrid coexistence) would otherwise take several seconds.
                    stamp = dt_util.now() + timedelta(milliseconds=500)
                    value = stamp.replace(microsecond=0, tzinfo=None)
                words = encode_reg(reg, value, current)
                _LOGGER.info("Writing %s (0x%04X) = %r -> %s%s", key, reg.address, value, words,
                             f" (user {user_id})" if user_id else "")
                # Count the attempt before sending: failing writes also count, so a
                # failure loop is capped as well (restores are counted but never blocked).
                if reg.access != "W":
                    self._note_write(key)
                await self._write_words(reg.address, words)

                if reg.access == "W":
                    return value

                await asyncio.sleep(self.WRITE_SETTLE_SECONDS)
                back = await self.read_holding_registers(self._unit, reg.address, reg.length, max_retries=1)
                if back != words:
                    raise tagged(WriteVerifyError, lang, "verify_failed", name=reg.name, written=words, read=back)
                for i, w in enumerate(back):
                    self._raw_words[reg.address + i] = w
                new_value = decode_reg(reg, back)
                self.confirmed_writes[key] = (datetime.now(timezone.utc).replace(microsecond=0), new_value)
                data = dict(self.data or {})
                data[key] = new_value
                # update the partner field in the same register (weekdays/power)
                for other in CONTROL_BY_KEY.values():
                    if other.address == reg.address and other.key != key and other.dtype in ("hi", "lo"):
                        data[other.key] = decode_reg(other, back)
                self.data = data
                self._force_config_read = True
            finally:
                await self.close()

        self.async_set_updated_data(dict(self.data))
        return new_value

    async def _async_update_data(self) -> dict:
        """Fetch data; serialised against write operations."""
        async with self._io_lock:
            return await self._async_update_data_locked()

    async def _async_update_data_locked(self) -> dict:
        """Fetch data for Home Assistant's DataUpdateCoordinator."""
        if self._is_stopping():
            if self.data:
                return dict(self.data)
            raise ConnectionException("Home Assistant is stopping; update skipped.")

        loop_time = asyncio.get_running_loop().time()

        if loop_time < self._suspend_until:
            remaining = self._suspend_until - loop_time
            _LOGGER.debug(
                "Modbus polling suspended for %.1f more seconds after previous failure.",
                remaining,
            )

            await self.close()

            if self.data:
                return dict(self.data)

            raise ConnectionException("Modbus polling temporarily suspended")

        try:
            async with asyncio.timeout(self.UPDATE_TIMEOUT_SECONDS):
                await self.ensure_modbus_connection()

                all_read_data = dict(self.data) if self.data else {}

                if not self._inverter_data:
                    inverter_data: dict = {}
                    inverter_ok = await self._run_read_block(
                        "inverter_data",
                        self.read_device_info,
                        inverter_data,
                        required=False,
                    )
                    if inverter_ok and inverter_data:
                        self._inverter_data = inverter_data

                all_read_data.update(self._inverter_data)

                ok_count = 0
                # Main values in the proven order; the grid values have their own plausibility check.
                for step_name, blocks in core_values.STEPS:
                    read = self.read_grid_ac if step_name == "grid_ac_data" else (
                        lambda blocks=blocks: self.read_core_step(blocks))
                    ok_count += int(await self._run_read_block(step_name, read, all_read_data))

                if ok_count > 0 and self.extended_read:
                    extended: dict = {}
                    try:
                        async with asyncio.timeout(self.EXTENDED_BUDGET_SECONDS):
                            await self._read_extended_blocks(extended)
                    except asyncio.TimeoutError:
                        _LOGGER.warning(
                            "Extended register reads exceeded %.0f s; core data kept, "
                            "remaining blocks skipped this cycle.", self.EXTENDED_BUDGET_SECONDS,
                        )
                        await self._reset_connection_after_error()
                    finally:
                        all_read_data.update(extended)

                if ok_count == 0 and not all_read_data:
                    raise ConnectionException(
                        "All Modbus read blocks failed and no cached data exists."
                    )

                if ok_count == 0:
                    self._failure_count += 1
                    cooldown = min(
                        self.INITIAL_FAILURE_COOLDOWN_SECONDS * self._failure_count,
                        self.MAX_FAILURE_COOLDOWN_SECONDS,
                    )
                    self._suspend_until = asyncio.get_running_loop().time() + cooldown
                    _LOGGER.warning(
                        "All volatile Modbus read blocks failed. Keeping cached data and "
                        "suspending polling for %s seconds after %s consecutive failure(s).",
                        cooldown,
                        self._failure_count,
                    )
                else:
                    self._failure_count = 0
                    self._suspend_until = 0.0

                self.data = all_read_data
                return dict(all_read_data)

        except asyncio.TimeoutError as e:
            self._failure_count += 1
            cooldown = min(
                self.INITIAL_FAILURE_COOLDOWN_SECONDS * self._failure_count,
                self.MAX_FAILURE_COOLDOWN_SECONDS,
            )
            self._suspend_until = asyncio.get_running_loop().time() + cooldown

            _LOGGER.error(
                "Timed out during Modbus update cycle. Suspending polling for %s seconds "
                "after %s consecutive failure(s): %s",
                cooldown,
                self._failure_count,
                e,
                exc_info=True,
            )
            await self._reset_connection_after_error()

            if self.data:
                return dict(self.data)

            raise

        except Exception as e:
            self._failure_count += 1
            cooldown = min(
                self.INITIAL_FAILURE_COOLDOWN_SECONDS * self._failure_count,
                self.MAX_FAILURE_COOLDOWN_SECONDS,
            )
            self._suspend_until = asyncio.get_running_loop().time() + cooldown

            _LOGGER.error(
                "Modbus update cycle failed. Suspending polling for %s seconds after %s "
                "consecutive failure(s): %s",
                cooldown,
                self._failure_count,
                e,
                exc_info=True,
            )
            await self._reset_connection_after_error()

            if self.data:
                return dict(self.data)

            raise

        finally:
            # Keep the original short-lived connection behavior. This avoids long
            # stale sockets in the SAJ/KiwiGrid coexistence scenario. The cost is
            # one reconnect per coordinator update.
            await self.close()

    # ------------------------------------------------------------------
    # Main values (core_values.py): device info, status, battery, PV, flows, counters, BMS
    # ------------------------------------------------------------------
    async def _read_core_block(self, block: core_values.CoreBlock) -> dict:
        """Read one block of the main values and convert it."""
        kwargs = {} if block.retries is None else {"max_retries": block.retries}
        words = await self.read_holding_registers(self._unit, block.start, block.count, **kwargs)
        return core_values.decode(block, words)

    async def read_core_step(self, blocks: tuple) -> dict:
        """Read the blocks of one step one after the other; the step fails as a whole."""
        values: dict = {}
        for block in blocks:
            values.update(await self._read_core_block(block))
        return core_values.derive(values)

    async def read_device_info(self) -> dict:
        """Device type, serial number and versions (read once after start)."""
        return await self.read_core_step((core_values.INFO,))

    async def read_grid_ac(self) -> dict:
        """Grid voltages and frequency; short invalid readings keep the last good values."""
        try:
            values = await self._read_core_block(core_values.GRID_AC)
        except Exception as err:
            _LOGGER.warning("Error reading AC grid data: %s", err, exc_info=True)
            if self._last_good_grid_ac_data:
                return dict(self._last_good_grid_ac_data)
            raise
        if core_values.grid_ac_plausible(values):
            self._last_good_grid_ac_data = dict(values)
            return values
        if self._last_good_grid_ac_data:
            if core_values.grid_ac_all_zero(values):
                _LOGGER.warning("Ignoring temporary zero grid AC reading from inverter. Keeping last valid values.")
            else:
                _LOGGER.warning("Ignoring implausible grid AC reading %s. Keeping last valid values.", values)
            return dict(self._last_good_grid_ac_data)
        _LOGGER.warning("Grid AC reading invalid and no cached valid values available: %s", values)
        return {}
