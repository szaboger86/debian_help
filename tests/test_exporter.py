"""Az exportáló és a Markdown-átalakító tesztjei."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sugo.exporter import export_html_folder, safe_name  # noqa: E402
from sugo.store import Store, StoreError, asset_url  # noqa: E402


class TestExport(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.store = Store.create(self.dir / "t.db")

    def tearDown(self):
        self.store.close()
        self._tmp.cleanup()

    def test_structure_and_names(self):
        f = self.store.add_folder(None, "Rendszer/Hang")                 # tiltott karakter
        self.store.add_page(f, "Audio", "<p>a</p>")
        self.store.add_page(f, "Audio", "<p>b</p>")                      # azonos cím
        self.store.add_page(None, "Gyökér", "<p>g</p>")
        n = export_html_folder(self.store, self.dir / "ki")
        self.assertEqual(n, 3)
        names = sorted(str(p.relative_to(self.dir / "ki")) for p in (self.dir / "ki").rglob("*.html"))
        self.assertEqual(names, ["Gyökér.html", "Rendszer_Hang/Audio (2).html", "Rendszer_Hang/Audio.html"])
        self.assertEqual((self.dir / "ki" / "Rendszer_Hang" / "Audio.html").read_text(encoding="utf-8"), "<p>a</p>")

    def test_trash_not_exported(self):
        a = self.store.add_page(None, "Marad", "<p>x</p>")
        b = self.store.add_page(None, "Törölt", "<p>y</p>")
        self.store.delete(b)
        self.assertEqual(export_html_folder(self.store, self.dir / "ki"), 1)
        self.assertEqual([p.name for p in (self.dir / "ki").iterdir()], ["Marad.html"])
        self.assertTrue(a)

    def test_images_exported_with_relative_paths(self):
        img = self.store.add_asset("kép.png", "image/png", b"PNGDATA")
        f = self.store.add_folder(None, "Mappa")
        self.store.add_page(f, "Lap", f'<img src="{asset_url(img)}">')
        self.store.add_page(None, "Gyökér", f'<img src="{asset_url(img)}"><img src="{asset_url(999)}">')
        export_html_folder(self.store, self.dir / "ki")
        out = self.dir / "ki"
        self.assertIn('src="../assets/', (out / "Mappa" / "Lap.html").read_text(encoding="utf-8"))
        root_html = (out / "Gyökér.html").read_text(encoding="utf-8")
        self.assertIn('src="assets/', root_html)
        self.assertIn(asset_url(999), root_html)                         # hiányzó kép érintetlen
        self.assertEqual([p.read_bytes() for p in (out / "assets").iterdir()], [b"PNGDATA"])

    def test_target_must_be_empty(self):
        (self.dir / "van").mkdir()
        (self.dir / "van" / "x.txt").write_text("x")
        with self.assertRaises(StoreError):
            export_html_folder(self.store, self.dir / "van")
        empty = self.dir / "ures"
        empty.mkdir()
        export_html_folder(self.store, empty)                           # üres mappa elfogadott

    def test_safe_name(self):
        self.assertEqual(safe_name('a/b:c*d?"e'), "a_b_c_d__e")
        self.assertEqual(safe_name("  ..  "), "nevtelen")


class TestMarkdownToHtml(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_converts_headings_lists_and_code(self):
        from sugo.html_export import markdown_to_html
        html = markdown_to_html("# Cím\n\n- egy\n- kettő\n\n```python\nprint(1)\n```\n")
        self.assertIn("Cím", html)
        self.assertIn("<li", html)
        self.assertIn("Monospace", html)
        self.assertNotIn("font-family:'", html[html.index("<body"):html.index("<body") + 100])

    def test_empty_alt_image_is_kept(self):
        from sugo.html_export import markdown_to_html
        self.assertIn("<img", markdown_to_html("![](logo.png)\n\nszöveg"))


if __name__ == "__main__":
    unittest.main()
