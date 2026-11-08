"""Az eredeti HTML oldalak visszaállításának tesztjei."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sugo.importer import import_content_tree  # noqa: E402
from sugo.restore import restore_original_pages  # noqa: E402
from sugo.store import Store, parse_asset_url  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\nlogo"


class RestoreTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.src = self.dir / "sources"
        self.orig = self.dir / "archive"
        for d in (self.src / "py", self.src / "x", self.orig / "py", self.orig / "x"):
            d.mkdir(parents=True)
        # "jelenlegi" (átalakított) fájlok
        (self.src / "welcome.html").write_text("<h1>Üdv</h1><p>átalakított</p>", encoding="utf-8")
        (self.src / "py" / "begin.html").write_text("<h1>Python</h1><p>átalakított py</p>", encoding="utf-8")
        (self.src / "py" / "dup.html").write_text("<p>stub szöveg</p>", encoding="utf-8")
        (self.src / "x" / "csak_md.html").write_text("<p>csak jelenlegi</p>", encoding="utf-8")
        (self.src / "py" / "logo.png").write_bytes(PNG)
        # eredetik
        (self.orig / "welcome.html").write_text("<html><h1 style='color:blue'>Üdv</h1><p>ERETEDI</p></html>", encoding="utf-8")
        (self.orig / "py" / "begin.html").write_text('<h1>Python</h1><img src="/regi/utvonal/logo.png"><p>ERETEDI py</p>', encoding="utf-8")
        (self.orig / "py" / "dup.html").write_text("<p>ERETEDI dup</p>", encoding="utf-8")
        (self.orig / "x" / "ures.html").write_text("", encoding="utf-8")
        self.tree = {
            "Üdvözöllek!": self.src / "welcome.html",
            "Python": {"Első lépések": self.src / "py" / "begin.html"},
            "Csak md": self.src / "x" / "csak_md.html",
            "Üres": self.src / "x" / "ures.html",
        }
        self.store = Store.create(self.dir / "t.db")
        import_content_tree(self.store, self.tree, self.src)       # dup.html a Besorolatlanba kerül

    def tearDown(self):
        self.store.close()
        self._tmp.cleanup()

    def node(self, title):
        return next(n for _d, n in self.store.walk() if n.title == title)

    def html_of(self, title):
        return self.store.page_html(self.node(title).id)


class TestRestore(RestoreTestCase):
    def test_restores_by_title_with_history_and_images(self):
        res = restore_original_pages(self.store, self.tree, self.orig, self.src)
        self.assertIn("Üdvözöllek!", res.restored)
        self.assertIn("Első lépések", res.restored)
        self.assertIn("ERETEDI", self.html_of("Üdvözöllek!"))
        py = self.html_of("Első lépések")
        self.assertIn("ERETEDI py", py)
        asset_id = parse_asset_url(py.split('src="')[1].split('"')[0])           # a logó a régi útvonal helyett fájlnév alapján
        self.assertEqual(self.store.get_asset(asset_id).data, PNG)
        self.assertEqual(res.assets, 1)
        snaps = self.store.snapshots(self.node("Üdvözöllek!").id)
        self.assertEqual(len(snaps), 2)                                            # az átalakított állapot megmaradt
        self.assertIn("átalakított", self.store.snapshot_html(snaps[1].id))

    def test_unplaced_page_found_by_current_content(self):
        res = restore_original_pages(self.store, self.tree, self.orig, self.src)
        self.assertIn(str(Path("py") / "dup.html"), res.restored)
        besorolatlan = [n for _d, n in self.store.walk() if n.title == "Besorolatlan"][0]
        page = self.store.children(besorolatlan.id)
        dup = [p for p in page if "ERETEDI dup" in self.store.page_html(p.id)]
        self.assertEqual(len(dup), 1)

    def test_missing_original_and_missing_page_reported(self):
        res = restore_original_pages(self.store, self.tree, self.orig, self.src)
        self.assertIn("Csak md", res.no_original)                                  # nincs eredeti fájl
        self.assertIn("Üres", res.no_original)                                     # az eredeti üres
        self.assertEqual(res.no_page, [])
        self.assertIn("csak jelenlegi", self.html_of("Csak md"))                   # érintetlen

    def test_idempotent(self):
        restore_original_pages(self.store, self.tree, self.orig, self.src)
        again = restore_original_pages(self.store, self.tree, self.orig, self.src)
        self.assertEqual(again.restored, [])
        self.assertEqual(again.no_page, [])                                        # a már visszaállított besorolatlan is megvan
        self.assertIn(str(Path("py") / "dup.html"), again.unchanged)
        self.assertIn("Üdvözöllek!", again.unchanged)
        self.assertEqual(len(self.store.snapshots(self.node("Üdvözöllek!").id)), 2)

    def test_dry_run_changes_nothing(self):
        before = self.html_of("Üdvözöllek!")
        res = restore_original_pages(self.store, self.tree, self.orig, self.src, dry_run=True)
        self.assertIn("Üdvözöllek!", res.restored)
        self.assertEqual(self.html_of("Üdvözöllek!"), before)
        self.assertEqual(len(self.store.snapshots(self.node("Üdvözöllek!").id)), 1)

    def test_only_restricts(self):
        res = restore_original_pages(self.store, self.tree, self.orig, self.src, only={"Üdvözöllek!"})
        self.assertEqual(res.restored, ["Üdvözöllek!"])
        self.assertIn("átalakított py", self.html_of("Első lépések"))

    def test_page_missing_from_database_reported(self):
        self.store.delete(self.node("Első lépések").id)
        res = restore_original_pages(self.store, self.tree, self.orig, self.src)
        self.assertIn("Első lépések", res.no_page)

    def test_user_renamed_page_still_found_by_content(self):
        self.store.rename(self.node("Üdvözöllek!").id, "Saját cím")
        res = restore_original_pages(self.store, self.tree, self.orig, self.src)
        self.assertIn("Üdvözöllek!", res.restored)                                 # tartalom-egyezéssel megtalálta
        self.assertIn("ERETEDI", self.html_of("Saját cím"))


if __name__ == "__main__":
    unittest.main()
