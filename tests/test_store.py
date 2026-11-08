"""A sugo.store egységtesztjei (GUI nélkül). Futtatás: .venv/bin/python -m unittest -v"""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sugo.store import (  # noqa: E402
    ASSET_SCHEME, MAX_SNAPSHOTS, SCHEMA_VERSION, Store, StoreError,
    asset_url, html_to_text, parse_asset_url,
)

QT_HTML = ('<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.0//EN" "http://www.w3.org/TR/REC-html40/strict.dtd">'
           '<html><head><meta name="qrichtext" content="1" /><style type="text/css">p, li { white-space: pre-wrap; }'
           '</style></head><body style=" font-weight:400;"><h1><span style=" font-size:xx-large;">Üdvözöllek</span></h1>'
           '<p>Első&nbsp;sor &amp; <b>fett</b></p><ul><li>elem egy</li><li>elem kettő</li></ul></body></html>')


class StoreTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.path = self.dir / "sugo.db"
        self.store = Store.create(self.path, name="Teszt súgó")

    def tearDown(self):
        try:
            self.store.close()
        except sqlite3.ProgrammingError:
            pass
        self._tmp.cleanup()


class TestCreateOpen(StoreTestCase):
    def test_create_sets_meta(self):
        self.assertEqual(self.store.name, "Teszt súgó")
        self.assertEqual(self.store.get_meta("schema_version"), str(SCHEMA_VERSION))
        self.assertIsNotNone(self.store.get_meta("created_at"))

    def test_create_refuses_to_overwrite(self):
        with self.assertRaises(StoreError):
            Store.create(self.path)

    def test_reopen_keeps_content(self):
        folder = self.store.add_folder(None, "Rendszer")
        page = self.store.add_page(folder, "Audio", "<p>hang</p>")
        self.store.close()
        with Store.open(self.path) as s:
            self.assertEqual(s.name, "Teszt súgó")
            self.assertEqual([n.title for n in s.children(None)], ["Rendszer"])
            self.assertEqual(s.page_html(page), "<p>hang</p>")

    def test_open_missing_file(self):
        with self.assertRaises(StoreError):
            Store.open(self.dir / "nincs.db")

    def test_open_foreign_sqlite_file(self):
        other = self.dir / "mas.db"
        c = sqlite3.connect(other)
        c.execute("CREATE TABLE x(a)")
        c.commit()
        c.close()
        with self.assertRaises(StoreError):
            Store.open(other)

    def test_open_not_a_database(self):
        junk = self.dir / "szoveg.db"
        junk.write_text("ez nem adatbázis", encoding="utf-8")
        with self.assertRaises(StoreError):
            Store.open(junk)

    def test_open_newer_schema_refused(self):
        self.store.set_meta("schema_version", str(SCHEMA_VERSION + 1))
        self.store.close()
        with self.assertRaises(StoreError):
            Store.open(self.path)

    def test_single_file_no_sidecars(self):
        self.store.add_page(None, "Oldal", "<p>x</p>")
        self.store.save_page(1, "<p>y</p>")
        self.store.close()
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["sugo.db"])


class TestTree(StoreTestCase):
    def test_add_and_order(self):
        a = self.store.add_folder(None, "A")
        b = self.store.add_folder(None, "B")
        p = self.store.add_page(a, "Oldal")
        self.assertEqual([n.title for n in self.store.children(None)], ["A", "B"])
        self.assertEqual([n.id for n in self.store.children(a)], [p])
        self.assertTrue(self.store.get_node(a).is_folder)
        self.assertFalse(self.store.get_node(p).is_folder)

    def test_page_cannot_have_children(self):
        p = self.store.add_page(None, "Oldal")
        with self.assertRaises(StoreError):
            self.store.add_page(p, "Aloldal")

    def test_empty_title_refused(self):
        with self.assertRaises(StoreError):
            self.store.add_folder(None, "   ")
        f = self.store.add_folder(None, "ok")
        with self.assertRaises(StoreError):
            self.store.rename(f, "")

    def test_walk_depth_first(self):
        a = self.store.add_folder(None, "A")
        a1 = self.store.add_folder(a, "A1")
        self.store.add_page(a1, "A1x")
        self.store.add_page(None, "Z")
        self.assertEqual([(d, n.title) for d, n in self.store.walk()],
                         [(0, "A"), (1, "A1"), (2, "A1x"), (0, "Z")])

    def test_rename(self):
        f = self.store.add_folder(None, "Régi")
        self.store.rename(f, "  Új  ")
        self.assertEqual(self.store.get_node(f).title, "Új")

    def test_move_to_index_and_renumber(self):
        ids = [self.store.add_page(None, t) for t in "ABC"]
        self.store.move(ids[2], None, 0)
        self.assertEqual([n.title for n in self.store.children(None)], ["C", "A", "B"])
        self.store.move(ids[0], None)                  # a végére
        self.assertEqual([n.title for n in self.store.children(None)], ["C", "B", "A"])

    def test_move_between_folders(self):
        f1 = self.store.add_folder(None, "F1")
        f2 = self.store.add_folder(None, "F2")
        p = self.store.add_page(f1, "P")
        self.store.move(p, f2)
        self.assertEqual(self.store.children(f1), [])
        self.assertEqual([n.id for n in self.store.children(f2)], [p])

    def test_move_folder_into_itself_or_descendant_refused(self):
        a = self.store.add_folder(None, "A")
        b = self.store.add_folder(a, "B")
        with self.assertRaises(StoreError):
            self.store.move(a, a)
        with self.assertRaises(StoreError):
            self.store.move(a, b)

    def test_move_into_page_refused(self):
        p = self.store.add_page(None, "P")
        q = self.store.add_page(None, "Q")
        with self.assertRaises(StoreError):
            self.store.move(q, p)

    def test_unknown_node(self):
        with self.assertRaises(StoreError):
            self.store.get_node(999)


class TestPagesAndSnapshots(StoreTestCase):
    def test_save_and_read(self):
        p = self.store.add_page(None, "P")
        self.assertEqual(self.store.page_html(p), "")
        self.assertTrue(self.store.save_page(p, "<p>egy</p>"))
        self.assertEqual(self.store.page_html(p), "<p>egy</p>")

    def test_unchanged_save_is_noop(self):
        p = self.store.add_page(None, "P", "<p>x</p>")
        before = len(self.store.snapshots(p))
        self.assertFalse(self.store.save_page(p, "<p>x</p>"))
        self.assertEqual(len(self.store.snapshots(p)), before)

    def test_folder_has_no_text(self):
        f = self.store.add_folder(None, "F")
        with self.assertRaises(StoreError):
            self.store.page_html(f)
        with self.assertRaises(StoreError):
            self.store.save_page(f, "x")

    def test_snapshot_limit_keeps_latest(self):
        p = self.store.add_page(None, "P")
        for i in range(MAX_SNAPSHOTS + 5):
            self.store.save_page(p, f"<p>v{i}</p>")
        snaps = self.store.snapshots(p)
        self.assertEqual(len(snaps), MAX_SNAPSHOTS)
        self.assertEqual(self.store.snapshot_html(snaps[0].id), f"<p>v{MAX_SNAPSHOTS + 4}</p>")
        self.assertEqual(self.store.snapshot_html(snaps[-1].id), "<p>v5</p>")

    def test_restore_snapshot(self):
        p = self.store.add_page(None, "P")
        self.store.save_page(p, "<p>régi</p>")
        old = self.store.snapshots(p)[0].id
        self.store.save_page(p, "<p>új</p>")
        self.store.restore_snapshot(old)
        self.assertEqual(self.store.page_html(p), "<p>régi</p>")
        self.assertEqual(self.store.snapshot_html(self.store.snapshots(p)[0].id), "<p>régi</p>")

    def test_failed_transaction_rolls_back(self):
        p = self.store.add_page(None, "P", "<p>x</p>")
        with self.assertRaises(StoreError):
            with self.store._tx():
                self.store.save_page(p, "<p>y</p>")
                self.store.add_page(p, "hibás szülő")      # oldal alá nem szabad
        self.assertEqual(self.store.page_html(p), "<p>x</p>")


class TestTrash(StoreTestCase):
    def setUp(self):
        super().setUp()
        self.f = self.store.add_folder(None, "Mappa")
        self.p1 = self.store.add_page(self.f, "Egy", "<p>egy</p>")
        self.p2 = self.store.add_page(self.f, "Kettő", "<p>kettő</p>")
        self.root = self.store.add_page(None, "Gyökér")

    def titles(self, parent=None):
        return [n.title for n in self.store.children(parent)]

    def test_delete_hides_subtree_and_lists_root_only(self):
        self.store.delete(self.f)
        self.assertEqual(self.titles(), ["Gyökér"])
        self.assertEqual([n.title for n in self.store.trash()], ["Mappa"])

    def test_restore_brings_back_whole_subtree(self):
        self.store.delete(self.f)
        self.store.restore(self.f)
        self.assertEqual(sorted(self.titles()), ["Gyökér", "Mappa"])
        self.assertEqual(sorted(self.titles(self.f)), ["Egy", "Kettő"])
        self.assertEqual(self.store.trash(), [])

    def test_earlier_deleted_child_stays_deleted(self):
        self.store.delete(self.p1)
        self.store.delete(self.f)
        self.store.restore(self.f)
        self.assertEqual(self.titles(self.f), ["Kettő"])
        self.assertEqual([n.title for n in self.store.trash()], ["Egy"])

    def test_restore_child_whose_parent_is_deleted_goes_to_root(self):
        self.store.delete(self.p1)
        self.store.delete(self.f)
        self.store.restore(self.p1)
        self.assertIn("Egy", self.titles())              # a gyökérben
        self.assertEqual(self.store.get_node(self.p1).parent_id, None)

    def test_cannot_add_into_deleted_folder(self):
        self.store.delete(self.f)
        with self.assertRaises(StoreError):
            self.store.add_page(self.f, "Új")

    def test_deleted_page_cannot_be_saved(self):
        self.store.delete(self.p1)
        with self.assertRaises(StoreError):
            self.store.save_page(self.p1, "<p>x</p>")

    def test_purge_requires_trash(self):
        with self.assertRaises(StoreError):
            self.store.purge(self.root)

    def test_purge_removes_everything(self):
        self.store.delete(self.f)
        self.store.purge(self.f)
        for nid in (self.f, self.p1, self.p2):
            with self.assertRaises(StoreError):
                self.store.get_node(nid)
        self.assertEqual(self.store.snapshots(self.p1), [])
        self.assertEqual(self.store.search("egy"), [])
        self.assertEqual(self.store.trash(), [])

    def test_empty_trash(self):
        self.store.delete(self.f)
        self.store.delete(self.root)
        self.store.empty_trash()
        self.assertEqual(self.store.trash(), [])
        self.assertEqual(self.titles(), [])


class TestSearch(StoreTestCase):
    def setUp(self):
        super().setUp()
        self.p = self.store.add_page(None, "Tudásbázis", QT_HTML)
        self.q = self.store.add_page(None, "Audio", "<p>Hangkártya beállítás pulseaudio-val</p>")

    def ids(self, query):
        return [h.node_id for h in self.store.search(query)]

    def test_accent_insensitive_title_and_text(self):
        self.assertEqual(self.ids("tudasbazis"), [self.p])
        self.assertEqual(self.ids("udvozollek"), [self.p])
        self.assertEqual(self.ids("hangkartya"), [self.q])

    def test_prefix_and_all_words_must_match(self):
        self.assertEqual(self.ids("hangk"), [self.q])
        self.assertEqual(self.ids("hangkartya beallitas"), [self.q])
        self.assertEqual(self.ids("hangkartya udvozollek"), [])

    def test_hit_has_snippet_with_marker(self):
        hit = self.store.search("pulseaudio")[0]
        self.assertIn("[", hit.snippet)

    def test_style_and_markup_not_indexed(self):
        self.assertEqual(self.ids("pre-wrap"), [])
        self.assertEqual(self.ids("xx-large"), [])

    def test_save_updates_index(self):
        self.store.save_page(self.q, "<p>Teljesen más: bluetooth</p>")
        self.assertEqual(self.ids("hangkartya"), [])
        self.assertEqual(self.ids("bluetooth"), [self.q])

    def test_rename_updates_index(self):
        self.store.rename(self.q, "Hangbeállítások")
        self.assertEqual(self.ids("hangbeallitasok"), [self.q])

    def test_trash_excluded_and_restore_included(self):
        self.store.delete(self.q)
        self.assertEqual(self.ids("hangkartya"), [])
        self.store.restore(self.q)
        self.assertEqual(self.ids("hangkartya"), [self.q])

    def test_garbage_queries_do_not_crash(self):
        for q in ("", "   ", '"', "AND OR", "a*b", "()", "' OR 1=1 --", "ű"):
            self.store.search(q)                          # nem dobhat kivételt


class TestAssets(StoreTestCase):
    def test_roundtrip_and_dedupe(self):
        a = self.store.add_asset("kep.png", "image/png", b"\x89PNG-adat")
        b = self.store.add_asset("masnev.png", "image/png", b"\x89PNG-adat")
        c = self.store.add_asset("masik.png", "image/png", b"mas-adat")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        asset = self.store.get_asset(a)
        self.assertEqual((asset.name, asset.mime, asset.data), ("kep.png", "image/png", b"\x89PNG-adat"))
        with self.assertRaises(StoreError):
            self.store.get_asset(999)

    def test_asset_url_helpers(self):
        self.assertEqual(asset_url(7), ASSET_SCHEME + "7")
        self.assertEqual(parse_asset_url(asset_url(7)), 7)
        self.assertIsNone(parse_asset_url("http://x/7"))
        self.assertIsNone(parse_asset_url(ASSET_SCHEME + "abc"))

    def test_remove_unused_keeps_referenced_pages_and_snapshots(self):
        used = self.store.add_asset("a", "image/png", b"1")
        old = self.store.add_asset("b", "image/png", b"2")
        gone = self.store.add_asset("c", "image/png", b"3")
        p = self.store.add_page(None, "P", f'<img src="{asset_url(old)}">')
        self.store.save_page(p, f'<img src="{asset_url(used)}">')   # 'old' már csak előzményben van
        self.assertEqual(self.store.remove_unused_assets(), 1)
        self.store.get_asset(used)
        self.store.get_asset(old)                                  # az előzmény még hivatkozik rá
        with self.assertRaises(StoreError):
            self.store.get_asset(gone)


class TestBackup(StoreTestCase):
    def test_backup_is_independent_copy(self):
        f = self.store.add_folder(None, "Mappa")
        p = self.store.add_page(f, "Oldal", "<p>tartalom</p>")
        img = self.store.add_asset("k.png", "image/png", b"abc")
        target = self.dir / "mentes" / "masolat.db"
        self.store.backup_to(target)
        self.assertEqual(sorted(x.name for x in target.parent.iterdir()), ["masolat.db"])
        with Store.open(target) as copy:
            self.assertEqual(copy.page_html(p), "<p>tartalom</p>")
            self.assertEqual(copy.get_asset(img).data, b"abc")
            self.assertEqual([h.node_id for h in copy.search("tartalom")], [p])
            copy.save_page(p, "<p>másolat</p>")
        self.assertEqual(self.store.page_html(p), "<p>tartalom</p>")   # az eredeti érintetlen

    def test_backup_refuses_existing_and_self(self):
        other = self.dir / "van.db"
        other.write_bytes(b"x")
        with self.assertRaises(StoreError):
            self.store.backup_to(other)
        with self.assertRaises(StoreError):
            self.store.backup_to(self.path)
        self.assertEqual(other.read_bytes(), b"x")


class TestHtmlToText(unittest.TestCase):
    def test_qt_html(self):
        text = html_to_text(QT_HTML)
        self.assertEqual(text.splitlines(), ["Üdvözöllek", "Első sor & fett", "elem egy", "elem kettő"])

    def test_empty(self):
        self.assertEqual(html_to_text(""), "")

    def test_real_page_if_present(self):
        page = Path(__file__).resolve().parent.parent / "sources" / "welcome.html"
        if page.exists():
            text = html_to_text(page.read_text(encoding="utf-8"))
            self.assertIn("Üdvözöllek", text)
            self.assertNotIn("pre-wrap", text)
            self.assertNotIn("<", text)


if __name__ == "__main__":
    unittest.main()
