"""Expert-mode password and confirmation of grid-operator settings (pure logic)."""
from __future__ import annotations

import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("expert_lock", ROOT / "custom_components" / "ampere_modbus" / "expert_lock.py")
E = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(E)

FAST = 1000   # few iterations keep the tests quick; the real default is E.ITERATIONS


class PasswordTest(unittest.TestCase):
    def test_hash_and_verify(self) -> None:
        h = E.hash_password("geheim123", iterations=FAST)
        self.assertTrue(h.startswith("pbkdf2_sha256$1000$"))
        self.assertNotIn("geheim123", h)
        self.assertTrue(E.verify_password("geheim123", h))
        self.assertFalse(E.verify_password("geheim124", h))
        self.assertFalse(E.verify_password("geheim123", None))
        self.assertFalse(E.verify_password("geheim123", "broken"))

    def test_salt_differs(self) -> None:
        self.assertNotEqual(E.hash_password("geheim123", iterations=FAST), E.hash_password("geheim123", iterations=FAST))

    def test_default_is_strong(self) -> None:
        self.assertGreaterEqual(E.ITERATIONS, 200_000)
        self.assertGreaterEqual(E.MIN_LENGTH, 8)

    def test_password_problem(self) -> None:
        self.assertEqual(E.password_problem("kurz", "kurz"), "expert_password_short")
        self.assertEqual(E.password_problem("geheim123", "geheim12"), "expert_password_mismatch")
        self.assertIsNone(E.password_problem("geheim123", "geheim123"))


class LockTest(unittest.TestCase):
    def setUp(self) -> None:
        self.lock = E.ExpertLock(E.hash_password("geheim123", iterations=FAST))

    def test_unlock_lasts_15_minutes(self) -> None:
        self.assertFalse(self.lock.unlocked(0))
        self.assertEqual(self.lock.unlock("geheim123", 100.0, "u1"), "ok")
        self.assertTrue(self.lock.unlocked(100.0 + 15 * 60 - 1))
        self.assertEqual(self.lock.remaining_s(100.0 + 60), 14 * 60)
        self.assertFalse(self.lock.unlocked(100.0 + 15 * 60))

    def test_lock_now(self) -> None:
        self.lock.unlock("geheim123", 0.0)
        self.lock.lock()
        self.assertFalse(self.lock.unlocked(1.0))

    def test_no_password(self) -> None:
        lock = E.ExpertLock(None)
        self.assertEqual(lock.unlock("anything", 0.0), "no_password")
        self.assertFalse(lock.unlocked(0.0))

    def test_block_after_five_wrong(self) -> None:
        for i in range(5):
            self.assertEqual(self.lock.unlock("falsch", float(i)), "wrong")
        # even the right password waits now
        self.assertEqual(self.lock.unlock("geheim123", 10.0), "blocked")
        self.assertGreater(self.lock.blocked_s(10.0), 0)
        self.assertEqual(self.lock.unlock("geheim123", 4.0 + 15 * 60 + 1), "ok")

    def test_success_clears_fails(self) -> None:
        for i in range(4):
            self.lock.unlock("falsch", float(i))
        self.assertEqual(self.lock.unlock("geheim123", 5.0), "ok")
        self.assertEqual(self.lock.fails, [])


class GridConfirmTest(unittest.TestCase):
    def test_second_same_value_confirms(self) -> None:
        g = E.GridConfirm()
        self.assertFalse(g.confirmed("export_limit_power", 60, "u1", 0.0))
        self.assertTrue(g.confirmed("export_limit_power", 60, "u1", 30.0))
        # used up: the next change needs a new confirmation
        self.assertFalse(g.confirmed("export_limit_power", 60, "u1", 31.0))

    def test_other_value_or_too_late(self) -> None:
        g = E.GridConfirm()
        g.confirmed("export_limit_power", 60, "u1", 0.0)
        self.assertFalse(g.confirmed("export_limit_power", 70, "u1", 10.0))
        self.assertFalse(g.confirmed("export_limit_power", 70, "u1", 10.0 + E.CONFIRM_SECONDS + 1))

    def test_other_user_does_not_confirm(self) -> None:
        g = E.GridConfirm()
        g.confirmed("grid_max_charge_power", 42, "u1", 0.0)
        self.assertFalse(g.confirmed("grid_max_charge_power", 42, "u2", 1.0))


if __name__ == "__main__":
    unittest.main()
