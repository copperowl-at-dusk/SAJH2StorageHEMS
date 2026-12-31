"""Further languages (Dutch): runtime texts, number format, catalogue and generated files."""
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
ROOT = REPO / "custom_components" / "ampere_modbus"
spec = importlib.util.spec_from_file_location("i18n_lang_test", ROOT / "i18n.py")
i18n = importlib.util.module_from_spec(spec)
sys.modules["i18n_lang_test"] = i18n
spec.loader.exec_module(i18n)


class Dutch(unittest.TestCase):
    def test_language_codes(self):
        # Dutch and Flemish map to Dutch; unknown languages still fall back to English.
        self.assertEqual(i18n.normalize("nl"), "nl")
        self.assertEqual(i18n.normalize("nl-BE"), "nl")
        self.assertEqual(i18n.normalize("fr"), "en")
        self.assertIn("nl", i18n.SUPPORTED)

    def test_runtime_text_and_number(self):
        # A message renders in Dutch with a decimal comma.
        self.assertEqual(i18n.t("nl", "write_disabled"), "Schrijven is uitgeschakeld in de opties van de integratie.")
        self.assertEqual(i18n.num("nl", 1.25, 1), "1,2")
        self.assertIn("nl", i18n.render_all(i18n.msg("write_disabled")))

    def test_every_runtime_text_has_dutch(self):
        # i18n_extra.py is generated from the catalogue; every message must be there.
        missing = [k for k, v in i18n.TEXTS.items() if "nl" not in v]
        self.assertEqual(missing, [])

    def test_translation_file(self):
        # The Home Assistant translation file exists and has the same keys as English.
        en = json.loads((ROOT / "translations" / "en.json").read_text(encoding="utf-8"))
        nl = json.loads((ROOT / "translations" / "nl.json").read_text(encoding="utf-8"))

        def keys(d, prefix=""):
            out = set()
            for k, v in d.items():
                out |= keys(v, f"{prefix}{k}.") if isinstance(v, dict) else {prefix + k}
            return out
        self.assertEqual(keys(en), keys(nl))

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_catalogue_complete(self):
        # Every English UI text (integration and cards) has a Dutch entry.
        result = subprocess.run([sys.executable, str(REPO / "tools" / "i18n_catalog.py"), "--check", "nl"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
