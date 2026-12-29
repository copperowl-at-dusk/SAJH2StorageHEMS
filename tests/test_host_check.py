"""Host check of the setup wizard (needs Home Assistant, skipped otherwise)."""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HAVE_HA = importlib.util.find_spec("homeassistant") is not None


@unittest.skipUnless(HAVE_HA, "needs Home Assistant")
class HostCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT))
        from custom_components.ampere_modbus.config_flow import is_valid_host
        cls.check = staticmethod(is_valid_host)

    def test_valid(self):
        for host in ("192.168.1.50", " 192.168.1.50 ", "fe80::1", "inverter", "saj-h2.local", "saj-h2.local.", "x" * 63):
            self.assertTrue(self.check(host), host)

    def test_invalid(self):
        for host in ("", "   ", "-bad.local", "bad-.local", "a..b", "under_score", "x" * 64, ".".join(["a" * 63] * 4),
                     "ümlaut.de", "192.168.1.256", "host name", None, 42):
            self.assertFalse(self.check(host), host)


if __name__ == "__main__":
    unittest.main()
