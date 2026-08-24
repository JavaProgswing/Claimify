import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "extension"


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((EXTENSION / "manifest.json").read_text(encoding="utf-8"))

    def test_manifest_wires_popup_and_worker(self):
        self.assertEqual(self.manifest["manifest_version"], 3)
        self.assertEqual(self.manifest["action"]["default_popup"], "popup.html")
        self.assertEqual(self.manifest["background"]["service_worker"], "service-worker.js")
        for name in ("popup.html", "popup.css", "popup.js", "service-worker.js"):
            self.assertTrue((EXTENSION / name).is_file(), name)

    def test_page_reader_uses_temporary_tab_access(self):
        self.assertTrue(
            {"activeTab", "scripting"}.issubset(set(self.manifest["permissions"]))
        )
        script = (EXTENSION / "popup.js").read_text(encoding="utf-8")
        self.assertIn("scripting.executeScript", script)
        self.assertIn("extractPageContent", script)
        self.assertIn("item.reference_text || item.text", script)

    def test_api_access_is_local_only(self):
        self.assertEqual(
            set(self.manifest["host_permissions"]),
            {"http://127.0.0.1:8000/*", "http://localhost:8000/*"},
        )


if __name__ == "__main__":
    unittest.main()
