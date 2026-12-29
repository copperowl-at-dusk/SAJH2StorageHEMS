"""The licence files must be complete and travel with the installed integration."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "ampere_modbus"


class LicenseFiles(unittest.TestCase):
    def test_copies_are_identical(self):
        for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
            self.assertEqual((ROOT / name).read_text("utf-8"), (COMPONENT / name).read_text("utf-8"), name)

    def test_copyright_lines(self):
        self.assertIn("Copyright (c) 2023 dboeni", (ROOT / "LICENSE").read_text("utf-8"))
        notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text("utf-8")
        for owner in ("dboeni", "Holger Freier", "Volodymyr Agafonkin"):
            self.assertIn(owner, notices)


if __name__ == "__main__":
    unittest.main()
