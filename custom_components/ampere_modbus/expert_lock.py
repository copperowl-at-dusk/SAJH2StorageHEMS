"""Expert-mode password and the confirmation of grid-operator settings (pure logic).

Expert registers (device-only settings) can be written only while expert mode is
unlocked.  Unlocking needs the password set when expert mode was switched on; it
lasts ``UNLOCK_MINUTES``.  The password is stored as a salted PBKDF2-SHA256 hash
(standard library only), never in plain text.  After ``MAX_FAILS`` wrong attempts
further attempts wait ``BLOCK_MINUTES``.

Registers whose value must match the agreement with the grid operator (§ 14a EnWG
dimming of the grid draw, § 9 EEG / grid connection agreement for the feed-in
limit) stay writable, but a change by a person must be confirmed: the first try
is refused with a warning, the same value again within ``CONFIRM_SECONDS`` is
written.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any, Optional

ITERATIONS = 200_000
MIN_LENGTH = 8
UNLOCK_MINUTES = 15
MAX_FAILS = 5
BLOCK_MINUTES = 15
CONFIRM_SECONDS = 120

# Registers with a rule of the grid operator: key → rule ("14a" or "eeg9").
GRID_RULES = {
    "grid_max_charge_power": "14a",        # 0x364F max. grid draw (dimming under § 14a EnWG)
    "grid_max_discharge_power": "eeg9",    # 0x3650 max. feed-in
    "export_limit_power": "eeg9",          # 0x365A feed-in limit power
    "export_limit_current": "eeg9",        # 0x365B feed-in limit current
    "export_limit_mode": "eeg9",           # 0x365C feed-in limit mode
}


def hash_password(password: str, salt: Optional[bytes] = None, iterations: int = ITERATIONS) -> str:
    """Return ``pbkdf2_sha256$<iterations>$<salt hex>$<hash hex>``."""
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: Optional[str]) -> bool:
    """True if ``password`` matches the stored hash (constant-time comparison)."""
    try:
        algo, iterations, salt, digest = (stored or "").split("$")
        if algo != "pbkdf2_sha256":
            return False
        test = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(test.hex(), digest)
    except (ValueError, TypeError):
        return False


def password_problem(password: str, repeat: str) -> Optional[str]:
    """Error key for a new password, None if it is fine."""
    if len(password or "") < MIN_LENGTH:
        return "expert_password_short"
    if password != repeat:
        return "expert_password_mismatch"
    return None


class ExpertLock:
    """Unlock state of expert mode (in memory only: a restart locks again)."""

    def __init__(self, stored_hash: Optional[str]) -> None:
        self.stored_hash = stored_hash
        self.until: float = 0.0          # monotonic time until which expert mode is unlocked
        self.fails: list[float] = []     # monotonic times of wrong attempts
        self.by: Optional[str] = None    # user who unlocked

    def unlocked(self, now: float) -> bool:
        return bool(self.stored_hash) and now < self.until

    def remaining_s(self, now: float) -> int:
        return max(0, int(self.until - now)) if self.unlocked(now) else 0

    def blocked_s(self, now: float) -> int:
        """Seconds until a new attempt is allowed (0 = allowed)."""
        recent = [t for t in self.fails if now - t < BLOCK_MINUTES * 60]
        self.fails = recent
        if len(recent) < MAX_FAILS:
            return 0
        return max(0, int(BLOCK_MINUTES * 60 - (now - recent[-MAX_FAILS])))

    def unlock(self, password: str, now: float, user_id: Optional[str] = None) -> str:
        """Try to unlock; returns "ok", "no_password", "blocked" or "wrong"."""
        if not self.stored_hash:
            return "no_password"
        if self.blocked_s(now):
            return "blocked"
        if not verify_password(password, self.stored_hash):
            self.fails.append(now)
            return "wrong"
        self.fails.clear()
        self.until = now + UNLOCK_MINUTES * 60
        self.by = user_id
        return "ok"

    def check(self, password: str, now: float) -> str:
        """Check the password without unlocking (password change); wrong attempts count as for unlock."""
        if not self.stored_hash:
            return "no_password"
        if self.blocked_s(now):
            return "blocked"
        if not verify_password(password, self.stored_hash):
            self.fails.append(now)
            return "wrong"
        return "ok"

    def lock(self) -> None:
        self.until = 0.0
        self.by = None


class GridConfirm:
    """Two-step confirmation of a grid-operator setting by a person."""

    def __init__(self) -> None:
        self.pending: dict[tuple[str, Optional[str]], tuple[Any, float]] = {}

    def confirmed(self, key: str, value: Any, user_id: Optional[str], now: float) -> bool:
        """True on the second identical request within CONFIRM_SECONDS; the first one is remembered."""
        k = (key, user_id)
        prev = self.pending.get(k)
        if prev is not None and prev[0] == value and now - prev[1] <= CONFIRM_SECONDS:
            del self.pending[k]
            return True
        self.pending[k] = (value, now)
        return False
