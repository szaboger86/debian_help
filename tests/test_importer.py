"""A sugo.importer és sugo.sample_help tesztjei (GUI nélkül)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sugo.importer import (  # noqa: E402
    guess_title, humanize, import_content_tree, import_folder, placeholder_html,
)
from sugo.sample_help import populate_sample  # noqa: E402
from sugo.store import Store, parse_asset_url  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\nfake-image-bytes"


class ImporterTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.src = self.dir / "forras"
        self.src.mkdir()
        self.store = Store.create(self.dir / "t.db")

    def tearDown(self):
        self.store.close()
        self._tmp.cleanup()

    def write(self, rel, text="<p>x</p>", binary=None):
        path = self.src / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if binary is not None:
            path.write_bytes(binary)
        else:
            path.write_text(text, encoding="utf-8")
        return path

    def titles(self, parent=None):
        return [n.title for n in self.store.children(parent)]


class TestTitles(unittest.TestCase):
    def test_guess_title_from_h1(self):
        self.assertEqual(guess_title("<h1><span>Cím <b>itt</b></span></h1><p>x</p>", "fajl"), "Cím itt")

    def test_guess_title_fallback_and_humanize(self):
        self.assertEqual(guess_title("<p>nincs cím</p>", "html_uses-extended"), "Html uses extended")
        self.assertEqual(humanize("audio"), "Audio")

    def test_placeholder_escapes(self):
        self.assertEqual(placeholder_html("A & B <x>"), "<h1>A &amp; B &lt;x&gt;</h1>")


class TestImportFolder(ImporterTestCase):
    def test_structure_titles_and_order(self):
        self.write("zeta.html", "<h1>Utolsó</h1>")
        self.write("alfa.html", "<p>cím nélkül</p>")
        self.write("rendszer/audio.html", "<h1>Hang</h1>")
        self.write("rendszer/mely/kijelzo.html")
        res = import_folder(self.store, self.src)
        self.assertEqual((res.folders, res.pages), (2, 4))
        self.assertEqual(self.titles(), ["Rendszer", "Alfa", "Utolsó"])      # mappák elöl, név szerint
        rendszer = self.store.children(None)[0].id
        self.assertEqual(self.titles(rendszer), ["Mely", "Hang"])

    def test_skips_empty_hidden_and_other_files(self):
        self.write("ures.html", "")
        self.write(".rejtett.html", "<p>x</p>")
        self.write("jegyzet.txt", "szöveg")
        self.write("uresmappa/semmi.txt", "x")
        self.write("jo.html", "<h1>Jó</h1>")
        res = import_folder(self.store, self.src)
        self.assertEqual(self.titles(), ["Jó"])
        self.assertEqual((res.folders, res.pages), (0, 1))
        self.assertEqual(len(res.skipped), 1)                                 # az üres fájl

    def test_images_become_assets(self):
        self.write("lap/kep.png", binary=PNG)
        self.write("lap/oldal.html", '<h1>L</h1><p><img src="kep.png" width="10"></p>')
        res = import_folder(self.store, self.src)
        self.assertEqual(res.assets, 1)
        page = self.store.children(self.store.children(None)[0].id)[0]
        html = self.store.page_html(page.id)
        self.assertNotIn("kep.png", html)
        asset_id = parse_asset_url(html.split('src="')[1].split('"')[0])
        self.assertEqual(self.store.get_asset(asset_id).data, PNG)
        self.assertEqual(self.store.get_asset(asset_id).mime, "image/png")

    def test_same_image_twice_stored_once(self):
        self.write("a.html", '<img src="k.png">')
        self.write("b.html", '<img src="k.png">')
        self.write("k.png", binary=PNG)
        res = import_folder(self.store, self.src)
        self.assertEqual(res.assets, 1)

    def test_image_edge_cases_left_alone(self):
        outside = self.dir / "kivul.png"
        outside.write_bytes(PNG)
        self.write("a.html", '<img src="http://x/y.png"><img src="data:image/png;base64,AAAA">'
                             '<img src="hianyzik.png"><img src="../kivul.png">'
                             f'<img src="{outside}">')
        res = import_folder(self.store, self.src)
        html = self.store.page_html(self.store.children(None)[0].id)
        self.assertEqual(res.assets, 0)
        self.assertNotIn("sugo-asset", html)                  # gyökéren kívüli fájl nem kerül be
        self.assertEqual(len(res.missing_assets), 3)

    def test_markdown_needs_converter(self):
        self.write("jegyzet.md", "# Cím\n\nszöveg")
        res = import_folder(self.store, self.src)
        self.assertEqual(res.pages, 0)
        self.assertEqual(len(res.skipped), 1)
        res = import_folder(self.store, self.src,
                            md_to_html=lambda text, base: "<h1>MD</h1><p>" + text.splitlines()[0] + "</p>")
        self.assertEqual((res.pages, self.titles()), (1, ["MD"]))

    def test_import_is_atomic(self):
        self.write("a.html", "<h1>A</h1>")
        self.write("b.html", "<h1>B</h1>")
        (self.src / "b.html").chmod(0)                      # olvashatatlan -> hiba a feldolgozás közben
        try:
            with self.assertRaises(PermissionError):
                import_folder(self.store, self.src)
        finally:
            (self.src / "b.html").chmod(0o644)
        self.assertEqual(self.titles(), [])                  # semmi nem maradt félig


class TestImportContentTree(ImporterTestCase):
    def test_tree_structure_titles_placeholders_and_unplaced(self):
        self.write("welcome.html", "<h1>Eredeti cím</h1>")
        self.write("audio/audio.html", "<h1>Hang</h1>")
        self.write("audio/ures.html", "")
        self.write("extra/regi.html", "<h1>Régi lap</h1>")
        self.write("kep.png", binary=PNG)
        tree = {
            "Üdvözöllek!": self.src / "welcome.html",
            "Rendszer": {
                "Audio": self.src / "audio" / "audio.html",
                "Üres": self.src / "audio" / "ures.html",
                "Hiányzik": self.src / "nincs" / "nincs.html",
            },
        }
        res = import_content_tree(self.store, tree, self.src)
        self.assertEqual(self.titles(), ["Üdvözöllek!", "Rendszer", "Besorolatlan"])
        rendszer = self.store.children(None)[1].id
        self.assertEqual(self.titles(rendszer), ["Audio", "Üres", "Hiányzik"])
        self.assertEqual(sorted(res.placeholders), ["Hiányzik", "Üres"])
        self.assertEqual(res.unplaced, [str(Path("extra") / "regi.html")])
        # a menüfa címe számít (nem a lap <h1>-je), a tartalom az eredeti marad
        first = self.store.children(None)[0]
        self.assertIn("Eredeti cím", self.store.page_html(first.id))
        # a helyfoglaló oldal címsoros
        hianyzik = self.store.children(rendszer)[2]
        self.assertEqual(self.store.page_html(hianyzik.id), "<h1>Hiányzik</h1>")

    def test_no_unplaced_folder_when_everything_referenced(self):
        self.write("a.html")
        res = import_content_tree(self.store, {"A": self.src / "a.html"}, self.src)
        self.assertEqual(self.titles(), ["A"])
        self.assertEqual(res.unplaced, [])

    def test_imported_pages_are_searchable(self):
        self.write("a.html", "<h1>Hang</h1><p>pulseaudio beállítás</p>")
        import_content_tree(self.store, {"Audio": self.src / "a.html"}, self.src)
        self.assertEqual([h.title for h in self.store.search("beallitas")], ["Audio"])


class TestSampleHelp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = Store.create(Path(self._tmp.name) / "s.db")

    def tearDown(self):
        self.store.close()
        self._tmp.cleanup()

    def test_sample_structure(self):
        ids = populate_sample(self.store)
        self.assertEqual(len(ids), 5)
        roots = self.store.children(None)
        self.assertEqual([n.title for n in roots], ["Üdvözöllek!", "Első lépések"])
        self.assertEqual(len(self.store.children(roots[1].id)), 4)
        self.assertEqual(self.store.get_node(ids[0]).title, "Üdvözöllek!")

    def test_sample_is_searchable_and_clean(self):
        populate_sample(self.store)
        self.assertTrue(self.store.search("szerkesztes"))
        self.assertTrue(self.store.search("billentyuparancsok"))
        for _depth, node in self.store.walk():
            if not node.is_folder:
                self.assertTrue(self.store.page_html(node.id).startswith("<h1>"))


if __name__ == "__main__":
    unittest.main()
