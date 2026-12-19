import unittest
from pathlib import Path


class TestIndexHtmlUi(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.html = (root / "index.html").read_text(encoding="utf-8")
        self.js = (root / "app.js").read_text(encoding="utf-8")
        self.css = (root / "style.css").read_text(encoding="utf-8")

    def test_upload_paths(self):
        self.assertIn("async function apiFetch(", self.js)
        self.assertIn("await apiFetch('/api/upload_image'", self.js)
        self.assertIn("await tleInput.files[0].text()", self.js)
        self.assertIn("satellite.propagate(satellite.twoline2satrec(a,b)", self.js)
        for name in ("tleUploadBtn", "tleFileInput", "imageUploadBtn", "imageFileInput"):
            self.assertIn(f'id="{name}"', self.html)
            self.assertIn(f'getElementById("{name}")', self.js)

    def test_modal_overlay_uses_fixed_position(self):
        self.assertRegex(self.css, r"#namingModal\s*\{[^}]*position:\s*fixed;")

    def test_panel_controls(self):
        for name in ("sidebarToggle", "conjunctionClose", "detailClose"):
            self.assertIn(f'id="{name}"', self.html)
            self.assertIn(f'getElementById("{name}")', self.js)
