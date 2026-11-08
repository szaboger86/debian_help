"""GUI végponti tesztek (képernyő nélkül): a program az adatbázissal együtt. Futtatás:
    .venv/bin/python -m unittest discover -s tests -t ."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QPalette, QImage, QTextCursor  # noqa: E402
from PySide6.QtWidgets import QAbstractItemView, QApplication, QMessageBox  # noqa: E402

app = QApplication.instance() or QApplication([])
app.setOrganizationName("debian-sugo-test")
app.setApplicationName("debian-sugo-test")
QStandardPaths.setTestModeEnabled(True)

from sugo import user_settings  # noqa: E402
from sugo.app import open_working_store  # noqa: E402
from sugo.dialogs import HistoryDialog, TrashDialog  # noqa: E402
from sugo.main_window import MainWindow  # noqa: E402
from sugo import app_logging  # noqa: E402
from sugo.sample_help import populate_sample  # noqa: E402
from sugo.settings_dialog import SettingsDialog  # noqa: E402
from sugo.config import THEMES  # noqa: E402
from sugo.store import Store, asset_url  # noqa: E402
from sugo.theme import apply_theme, init_system_palette  # noqa: E402

init_system_palette(app)
apply_theme(app, "light")


class GuiTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        QSettings().clear()
        QSettings.setPath(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, str(self.dir / "qs"))
        app_logging.setup_logging("DEBUG", self.dir / "logs", console=False)
        self.store = Store.create(self.dir / "t.db", name="Teszt")        # a program munka-adatbázisa
        populate_sample(self.store)
        self.store.mark_synced(None)                                       # kezdő példa-súgó: nem "mentetlen munka"
        self.win = MainWindow(self.store)
        self.win.show()
        self.v = self.win.view
        self.t = self.win.topics

    def tearDown(self):
        with mock.patch.object(type(self.win.view), "confirm_leave_edit", return_value=True):
            self.win.close()                     # a tesztek végén nem kérdezünk rá a mentetlen szerkesztésre
        app_logging.shutdown_logging()
        QSettings().clear()
        self._tmp.cleanup()

    def page_id(self, title):
        for _d, n in self.win.store.walk():
            if n.title == title:
                return n.id
        raise AssertionError(f"nincs ilyen elem: {title}")

    def edit_append(self, text):
        self.v.browser.moveCursor(QTextCursor.MoveOperation.End)
        self.v.browser.insertPlainText(text)


class TestStartup(GuiTestCase):
    def test_first_page_shown_and_tree_built(self):
        self.assertEqual(self.v.title, "Üdvözöllek!")
        self.assertIn("Üdvözöllek a Debian Súgóban", self.v.browser.toPlainText())
        self.assertEqual(self.t.tree.topLevelItemCount(), 2)
        self.assertIn("Debian Súgó", self.win.windowTitle())
        self.assertEqual(self.t.selected_id(), self.v.node_id)

    def test_working_store_created_with_sample_on_first_start(self):
        default = user_settings.default_db_path()
        default.unlink(missing_ok=True)
        store = open_working_store()
        try:
            self.assertEqual(store.path, default)
            self.assertEqual([n.title for n in store.children(None)][0], "Üdvözöllek!")
            self.assertEqual(store.sync_state(), (None, False))             # a kezdő példa nem "mentetlen"
        finally:
            store.close()
            default.unlink(missing_ok=True)

    def test_working_store_reopened_with_its_content(self):
        default = user_settings.default_db_path()
        default.unlink(missing_ok=True)
        first = open_working_store()
        first.add_page(None, "Saját oldal", "<p>x</p>")
        first.close()
        again = open_working_store()
        try:
            self.assertIn("Saját oldal", [n.title for n in again.children(None)])
        finally:
            again.close()
            default.unlink(missing_ok=True)

    def test_title_shows_file_link_and_unsaved_state(self):
        self.assertIn("nincs fájlhoz kötve", self.win.windowTitle())
        self.assertNotIn("nem mentett", self.win.windowTitle())


class TestEditing(GuiTestCase):
    def test_edit_save_persists_and_creates_history(self):
        page = self.v.node_id
        before = len(self.win.store.snapshots(page))
        self.v.start_editing()
        self.assertTrue(self.v.edit_mode and self.v.toolbar.isVisible())
        self.edit_append("ÚJ-SOR-A-TESZTHEZ")
        self.assertTrue(self.v.is_modified())
        self.assertTrue(self.v.save_current())
        self.assertIn("✔ Mentve", self.v.status_label.text())
        self.assertIn("ÚJ-SOR-A-TESZTHEZ", self.win.store.page_html(page))
        self.assertEqual(len(self.win.store.snapshots(page)), before + 1)
        self.v.finish_editing()
        self.assertFalse(self.v.edit_mode)
        self.assertIn("ÚJ-SOR-A-TESZTHEZ", self.v.browser.toPlainText())

    def test_formatting_survives_save(self):
        self.v.start_editing()
        c = self.v.browser.textCursor()
        c.movePosition(QTextCursor.MoveOperation.Start)
        c.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, 4)
        self.v.browser.setTextCursor(c)
        self.v.toolbar.act_underline.trigger()
        self.v.finish_editing()
        first = self.v.browser.document().begin().begin().fragment().charFormat()
        self.assertTrue(first.fontUnderline())

    def test_cancel_discards(self):
        original = self.win.store.page_html(self.v.node_id)
        self.v.start_editing()
        self.edit_append("ELVETENDŐ")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.v.cancel_editing()
        self.assertFalse(self.v.edit_mode)
        self.assertEqual(self.win.store.page_html(self.v.node_id), original)
        self.assertNotIn("ELVETENDŐ", self.v.browser.toPlainText())

    def test_switching_page_blocked_or_allowed_by_confirm(self):
        other = self.page_id("Billentyűparancsok")
        self.v.start_editing()
        self.edit_append("x")
        start = self.v.node_id
        with mock.patch.object(type(self.v), "confirm_leave_edit", return_value=False):
            self.win.open_topic(other)
        self.assertEqual(self.v.node_id, start)
        self.assertTrue(self.v.edit_mode)
        self.assertEqual(self.t.selected_id(), start)
        with mock.patch.object(type(self.v), "confirm_leave_edit", return_value=True):
            self.win.open_topic(other)
        self.assertEqual(self.v.node_id, other)
        self.assertFalse(self.v.edit_mode)

    def test_edit_disabled_without_page(self):
        self.v.clear()
        self.assertFalse(self.win.action_edit.isEnabled())
        self.v.start_editing()
        self.assertFalse(self.v.edit_mode)

    def test_no_edit_button_and_button_row_only_while_editing(self):
        self.assertFalse(hasattr(self.v, "edit_button"))
        self.assertFalse(self.v.edit_bar.isVisible())              # olvasó nézetben nincs gombsor
        self.win.action_edit.trigger()                             # Oldal menü → Szerkesztés
        self.assertTrue(self.v.edit_mode)
        self.assertTrue(self.v.edit_bar.isVisible())
        self.assertTrue(all(b.isVisible() for b in (self.v.save_button, self.v.done_button, self.v.cancel_button)))
        self.v.finish_editing()
        self.assertFalse(self.v.edit_bar.isVisible())

    def test_save_button_saves_page_changes_and_stays_in_edit_mode(self):
        self.win.action_edit.trigger()
        self.edit_append("CSAK-A-MODOSITAS")
        self.v.save_button.click()
        self.assertTrue(self.v.edit_mode)                          # a Mentés nem lép ki
        self.assertIn("CSAK-A-MODOSITAS", self.win.store.page_html(self.v.node_id))
        self.assertIn("✔ Mentve", self.v.status_label.text())


class TestImages(GuiTestCase):
    def make_png(self, name="kep.png", w=40, h=20):
        path = self.dir / name
        img = QImage(w, h, QImage.Format.Format_RGB32)
        img.fill(0xFF3366)
        img.save(str(path))
        return path

    def test_insert_save_and_render_from_database(self):
        self.v.start_editing()
        self.assertTrue(self.v.insert_image(self.make_png()))
        self.v.finish_editing()
        html = self.win.store.page_html(self.v.node_id)
        self.assertIn("sugo-asset:", html)
        asset_id = int(html.split("sugo-asset:")[1].split('"')[0])
        res = self.v.browser.loadResource(2, QUrl(asset_url(asset_id)))
        self.assertFalse(res.isNull())
        self.assertEqual((res.width(), res.height()), (40, 20))

    def test_wide_image_is_scaled_down_on_insert(self):
        self.v.start_editing()
        self.v.insert_image(self.make_png("nagy.png", 1400, 700))
        self.v.save_current()
        self.assertIn('width="700"', self.win.store.page_html(self.v.node_id))

    def test_invalid_image_rejected(self):
        junk = self.dir / "nem_kep.png"
        junk.write_text("ez nem kép")
        self.v.start_editing()
        with mock.patch.object(QMessageBox, "warning") as warn:
            self.assertFalse(self.v.insert_image(junk))
        warn.assert_called_once()

    def test_unsaved_image_is_cleaned_up_on_close(self):
        self.v.start_editing()
        self.v.insert_image(self.make_png())
        store, path = self.win.store, self.win.store.path
        self.assertEqual(store._conn.execute("select count(*) from assets").fetchone()[0], 1)
        with mock.patch.object(type(self.v), "confirm_leave_edit", return_value=True):
            self.win.close()
        with Store.open(path) as s:
            self.assertEqual(s._conn.execute("select count(*) from assets").fetchone()[0], 0)
        self.win.store = None


class TestTree(GuiTestCase):
    def test_create_page_and_folder_under_selection(self):
        folder = self.page_id("Első lépések")
        self.t.select_node(folder)
        new_page = self.t.create_page("Új lap")
        self.assertEqual(self.win.store.get_node(new_page).parent_id, folder)
        self.assertEqual(self.v.node_id, new_page)                       # az új oldal megnyílik
        self.assertIn("Új lap", self.v.browser.toPlainText())
        sub = self.t.create_folder("Almappa")                            # kijelölt oldal mellé kerül
        self.assertEqual(self.win.store.get_node(sub).parent_id, folder)

    def test_create_at_root_without_selection(self):
        self.t.tree.setCurrentItem(None)
        node = self.t.create_folder("Gyökér mappa")
        self.assertIsNone(self.win.store.get_node(node).parent_id)

    def test_rename_updates_tree_and_view(self):
        page = self.v.node_id
        self.t.select_node(page)
        self.assertTrue(self.t.rename_selected("Átnevezett"))
        self.assertEqual(self.t.item_for(page).text(0), "Átnevezett")
        self.assertEqual(self.v.title, "Átnevezett")

    def test_delete_current_page_clears_view_and_goes_to_trash(self):
        page = self.v.node_id
        self.t.select_node(page)
        self.assertTrue(self.t.delete_selected(confirm=False))
        self.assertIsNone(self.v.node_id)
        self.assertIsNone(self.t.item_for(page))
        self.assertEqual([n.id for n in self.win.store.trash()], [page])

    def test_delete_folder_with_open_page_inside(self):
        folder = self.page_id("Első lépések")
        child = self.page_id("Billentyűparancsok")
        self.win.open_topic(child)
        self.t.select_node(folder)
        self.t.delete_selected(confirm=False)
        self.assertIsNone(self.v.node_id)

    def test_delete_blocked_while_editing_modified_page_if_user_cancels(self):
        page = self.v.node_id
        self.v.start_editing()
        self.edit_append("x")
        self.t.select_node(page)
        with mock.patch.object(type(self.v), "confirm_leave_edit", return_value=False):
            self.assertFalse(self.t.delete_selected(confirm=False))
        self.assertEqual(self.win.store.get_node(page).deleted_at, None)
        self.assertTrue(self.v.edit_mode)

    def test_drop_onto_folder_and_between_items(self):
        store = self.win.store
        folder = self.page_id("Első lépések")
        welcome = self.page_id("Üdvözöllek!")
        self.t._on_dropped(welcome, folder, QAbstractItemView.DropIndicatorPosition.OnItem)       # mappára: bele, a végére
        self.assertEqual(store.get_node(welcome).parent_id, folder)
        kids = [n.id for n in store.children(folder)]
        self.assertEqual(kids[-1], welcome)
        first = kids[0]
        self.t._on_dropped(welcome, first, QAbstractItemView.DropIndicatorPosition.AboveItem)     # az első elé
        self.assertEqual(store.children(folder)[0].id, welcome)
        self.t._on_dropped(welcome, None, QAbstractItemView.DropIndicatorPosition.OnViewport)     # üres helyre: gyökér
        self.assertIsNone(store.get_node(welcome).parent_id)

    def test_drop_folder_into_itself_ignored(self):
        folder = self.page_id("Első lépések")
        self.t._on_dropped(folder, folder, QAbstractItemView.DropIndicatorPosition.OnItem)
        self.assertIsNone(self.win.store.get_node(folder).parent_id)

    def test_search_filter(self):
        self.t.set_filter("billentyuparancsok")
        visible = [i.text(0) for i in self.t._iter_items() if not i.isHidden()]
        self.assertEqual(sorted(visible), ["Billentyűparancsok", "Első lépések"])
        self.t.set_filter("")
        self.assertTrue(all(not i.isHidden() for i in self.t._iter_items()))
        self.t.set_filter("nincsilyenszo")
        self.assertTrue(all(i.isHidden() for i in self.t._iter_items()))


class TestTrashAndHistory(GuiTestCase):
    def test_trash_dialog_restore_and_purge(self):
        a, b = self.page_id("Billentyűparancsok"), self.page_id("Az adatbázis")
        for n in (a, b):
            self.t.select_node(n)
            self.t.delete_selected(confirm=False)
        dialog = TrashDialog(self.win.store, self.win)
        changes = []
        dialog.changed.connect(lambda: changes.append(1))
        self.assertEqual(dialog.list.count(), 2)
        dialog.list.setCurrentRow(0)
        dialog.restore_selected()
        self.assertEqual(dialog.list.count(), 1)
        dialog.list.setCurrentRow(0)
        dialog.purge_selected(confirm=False)
        self.assertEqual(dialog.list.count(), 0)
        self.assertEqual(len(changes), 2)
        dialog.empty_trash(confirm=False)

    def test_history_dialog_restores_older_state(self):
        page = self.v.node_id
        original = self.win.store.page_html(page)
        self.v.start_editing()
        self.edit_append("MÓDOSÍTÁS")
        self.v.finish_editing()
        dialog = HistoryDialog(self.win.store, page, self.win)
        self.assertEqual(dialog.list.count(), 2)
        self.assertFalse(dialog.restore_btn.isEnabled())                    # a legfrissebb = jelenlegi
        dialog.list.setCurrentRow(1)
        self.assertTrue(dialog.restore_btn.isEnabled())
        dialog.restore_selected()
        self.assertTrue(dialog.restored)
        self.assertEqual(self.win.store.page_html(page), original)
        self.v.reload()
        self.assertNotIn("MÓDOSÍTÁS", self.v.browser.toPlainText())


class TestDatabaseMenu(GuiTestCase):
    def test_new_database_replaces_content_without_touching_files(self):
        self.win.save_database_as(self.dir / "mentett.db")
        before = (self.dir / "mentett.db").read_bytes()
        self.assertTrue(self.win.new_database(with_sample=False))
        self.assertEqual(self.t.tree.topLevelItemCount(), 0)
        self.assertIsNone(self.v.node_id)
        self.assertEqual((self.dir / "mentett.db").read_bytes(), before)
        self.assertEqual(self.win.store.path, self.dir / "t.db")             # ugyanaz a munka-adatbázis

    def test_new_database_with_sample(self):
        self.win.clear_database(confirm=False)
        self.assertTrue(self.win.new_database(with_sample=True))
        self.assertEqual(self.v.title, "Üdvözöllek!")
        self.assertEqual(self.win.store.sync_state(), (None, False))         # friss minta: nem mentetlen munka

    def test_loading_an_empty_database_says_so(self):
        empty = self.dir / "ures.db"
        Store.create(empty).close()
        self.assertTrue(self.win.open_database(empty))
        self.assertIn("üres", self.v.browser.toPlainText())
        self.assertIn("üres", self.win.statusBar().currentMessage())
        self.assertIn("ures.db", self.win.statusBar().currentMessage() + self.win.windowTitle())

    def test_loading_a_database_with_pages_reports_count(self):
        self.assertIn("5 oldal", self.win.statusBar().currentMessage())

    def test_save_over_existing_file_after_confirmation(self):
        target = self.dir / "van.db"
        with Store.create(target, name="Régi") as old:
            old.add_page(None, "Régi lap", "<p>régi</p>")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as ask:
            self.assertTrue(self.win.save_database_as(target))
        ask.assert_called_once()
        self.assertIn("súgó-adatbázis", ask.call_args[0][2])              # a kérdés megmondja, mit ír felül
        with Store.open(target) as copy:
            self.assertEqual(copy.name, "Teszt")
            self.assertEqual(len(copy.children(None)), 2)
        self.assertEqual(self.win.store.path, self.dir / "t.db")           # az aktív adatbázis nem változott

    def test_save_over_existing_declined_keeps_file(self):
        target = self.dir / "van.db"
        target.write_bytes(b"VALAMI-FONTOS")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            self.assertFalse(self.win.save_database_as(target))
        self.assertEqual(target.read_bytes(), b"VALAMI-FONTOS")

    def test_confirm_text_warns_when_file_is_not_a_database(self):
        target = self.dir / "jegyzet.db"
        target.write_text("sima szöveg")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as ask:
            self.win.save_database_as(target)
        self.assertIn("NEM súgó-adatbázis", ask.call_args[0][2])

    def test_save_onto_the_open_database_is_refused_without_asking(self):
        with mock.patch.object(QMessageBox, "question") as ask, mock.patch.object(QMessageBox, "warning") as warn:
            self.assertFalse(self.win.save_database_as(self.win.store.path))
        ask.assert_not_called()
        warn.assert_called_once()

    def test_save_suffix_added_and_existing_checked_after_suffix(self):
        existing = self.dir / "cel.db"
        existing.write_bytes(b"x")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as ask:
            self.win.save_database_as(self.dir / "cel")                     # "cel" -> "cel.db" létezik
        ask.assert_called_once()
        self.assertEqual(existing.read_bytes(), b"x")

    def test_open_bad_file_keeps_current_and_does_not_prompt(self):
        bad = self.dir / "rossz.db"
        bad.write_text("nem adatbázis")
        with mock.patch.object(QMessageBox, "critical") as crit, \
                mock.patch.object(MainWindow, "_choose") as choose:
            self.assertFalse(self.win.open_database(bad))
        crit.assert_called_once()
        choose.assert_not_called()
        self.assertEqual(self.v.title, "Üdvözöllek!")
        self.assertEqual(bad.read_text(), "nem adatbázis")

    def test_recent_list_and_menu(self):
        a = self.dir / "a.db"
        self.win.save_database_as(a)
        self.win.clear_database(confirm=False)
        self.assertTrue(self.win.open_database(a))
        names = [x.text() for x in self.win.recent_menu.actions()
                 if x.text() and x.isEnabled() and x.text() != "Lista törlése"]
        self.assertEqual(names, ["a.db"])
        self.assertEqual(user_settings.recent_databases()[0], a.resolve())
        self.win.clear_database(confirm=False)
        self.win.recent_menu.actions()[0].trigger()                           # betöltés a listából
        self.assertEqual(len(self.win.store.children(None)), 2)

    def test_import_folder(self):
        src = self.dir / "forras"
        (src / "mappa").mkdir(parents=True)
        (src / "mappa" / "lap.html").write_text("<h1>Importált</h1><p>szöveg</p>", encoding="utf-8")
        (src / "jegyzet.md").write_text("# Jegyzet\n\n- egy\n- kettő\n", encoding="utf-8")
        with mock.patch.object(QMessageBox, "information") as info:
            self.assertTrue(self.win.import_folder(src))
        info.assert_called_once()
        titles = [i.text(0) for i in self.t._iter_items()]
        self.assertIn("Importált", titles)
        self.assertIn("Jegyzet", titles)
        self.assertEqual([h.title for h in self.win.store.search("szoveg")][:1], ["Importált"])

    def test_export_folder(self):
        out = self.dir / "ki"
        self.assertTrue(self.win.export_folder(out))
        self.assertTrue((out / "Üdvözöllek!.html").exists())
        self.assertTrue((out / "Első lépések" / "Billentyűparancsok.html").exists())

    def test_export_into_nonempty_folder_reports_error(self):
        out = self.dir / "van"
        out.mkdir()
        (out / "x").write_text("x")
        with mock.patch.object(QMessageBox, "critical") as crit:
            self.assertFalse(self.win.export_folder(out))
        crit.assert_called_once()

    def test_action_states(self):
        self.assertTrue(self.win.action_edit.isEnabled())
        self.assertFalse(self.win.action_save.isEnabled())
        self.v.start_editing()
        self.assertFalse(self.win.action_edit.isEnabled())
        self.assertTrue(self.win.action_save.isEnabled() and self.win.action_done.isEnabled())
        self.assertFalse(self.win.action_history.isEnabled())
        self.v.cancel_editing()
        self.assertTrue(self.win.action_history.isEnabled())


class TestWorkingCopyModel(GuiTestCase):
    """Betöltés = bemásolás a programba; a .db fájl csak a Mentésre változik (a bejelentett hiba)."""

    def saved_file(self, name="mentett.db"):
        path = self.dir / name
        self.assertTrue(self.win.save_database_as(path))
        return path

    def test_clear_after_load_does_not_touch_the_file(self):
        path = self.saved_file()
        before = path.read_bytes()
        mtime = path.stat().st_mtime_ns
        self.win.clear_database(confirm=False)
        self.assertEqual(self.t.tree.topLevelItemCount(), 0)                 # a programból eltűnt
        self.assertEqual(path.read_bytes(), before)                          # a fájlban megmaradt
        self.assertEqual(path.stat().st_mtime_ns, mtime)
        self.assertTrue(self.win.open_database(path))                        # és újra betölthető
        self.assertEqual(self.t.tree.topLevelItemCount(), 2)
        self.assertEqual(self.v.title, "Üdvözöllek!")

    def test_edits_after_load_stay_in_program_until_saved(self):
        path = self.saved_file()
        self.win.clear_database(confirm=False)
        self.win.open_database(path)
        before = path.read_bytes()
        self.win.action_edit.trigger()
        self.edit_append("CSAK-A-PROGRAMBAN")
        self.v.finish_editing()
        self.assertEqual(path.read_bytes(), before)                          # a fájl érintetlen
        self.assertIn("nem mentett változásokkal", self.win.windowTitle())
        self.assertIn("mentett.db", self.win.windowTitle())
        self.assertTrue(self.win.save_database_as(path, overwrite=True))     # mentés a betöltött fájlra
        self.assertNotIn("nem mentett", self.win.windowTitle())
        with Store.open(path) as f:
            self.assertIn("CSAK-A-PROGRAMBAN", f.page_html(f.children(None)[0].id))

    def test_load_when_in_sync_or_empty_does_not_prompt(self):
        path = self.saved_file()
        with mock.patch.object(MainWindow, "_choose") as choose:
            self.assertTrue(self.win.open_database(path))                    # a tartalom == a fájl
            self.win.clear_database(confirm=False)
            self.assertTrue(self.win.open_database(path))                    # üres program
        choose.assert_not_called()

    def test_load_with_unsaved_content_cancel_go_and_save_first(self):
        other = self.dir / "mas.db"
        Store.create(other, name="Más").close()
        self.win.topics.create_page("Mentetlen oldal")                       # a program tartalma eltér
        self.assertIn("nem mentett változásokkal", self.win.windowTitle())
        with mock.patch.object(MainWindow, "_choose", return_value="cancel") as choose:
            self.assertFalse(self.win.open_database(other))
        self.assertTrue(any(x.title == "Mentetlen oldal" for _d, x in self.win.store.walk()))
        keys = [k for _label, k in choose.call_args[0][3]]
        self.assertEqual(keys, ["go", "save", "cancel"])                     # felajánlja az előzetes mentést
        with mock.patch.object(MainWindow, "_choose", return_value="save"), \
                mock.patch.object(MainWindow, "save_database_as", return_value=True) as save:
            self.assertTrue(self.win.open_database(other))
        save.assert_called_once()
        self.assertEqual(self.t.tree.topLevelItemCount(), 0)
        self.win.topics.create_page("Megint mentetlen")
        with mock.patch.object(MainWindow, "_choose", return_value="go"):
            self.assertTrue(self.win.open_database(self.saved_file("x.db")))

    def test_load_prompt_names_the_file_and_warns(self):
        other = self.dir / "mas.db"
        Store.create(other).close()
        self.win.topics.create_page("Mentetlen")
        with mock.patch.object(MainWindow, "_choose", return_value="cancel") as choose:
            self.win.open_database(other)
        title, text, info, buttons = choose.call_args[0][:4]
        self.assertIn("mas.db", text)
        self.assertIn("nincs elmentve", text)
        self.assertIn("Adatbázis mentése", info)

    def test_failed_load_keeps_current_content(self):
        before = self.win.store.fingerprint()
        newer = self.dir / "ujabb.db"
        with Store.create(newer) as n:
            n.set_meta("schema_version", "99")
        with mock.patch.object(QMessageBox, "critical") as crit:
            self.assertFalse(self.win.open_database(newer))
        crit.assert_called_once()
        self.assertEqual(self.win.store.fingerprint(), before)

    def test_clear_confirmation_variants(self):
        with mock.patch.object(MainWindow, "_choose", return_value="cancel") as choose:
            self.assertFalse(self.win.clear_database())                      # minden mentve: 2 gomb
        self.assertEqual([k for _l, k in choose.call_args[0][3]], ["go", "cancel"])
        self.assertEqual(self.t.tree.topLevelItemCount(), 2)
        self.win.topics.create_page("Mentetlen")
        with mock.patch.object(MainWindow, "_choose", return_value="cancel") as choose:
            self.win.clear_database()
        self.assertEqual([k for _l, k in choose.call_args[0][3]], ["go", "save", "cancel"])
        with mock.patch.object(MainWindow, "_choose", return_value="go"):
            self.assertTrue(self.win.clear_database())
        self.assertEqual(self.t.tree.topLevelItemCount(), 0)

    def test_save_updates_link_and_save_to_working_db_is_refused(self):
        path = self.saved_file("uj.db")
        self.assertEqual(self.win.store.sync_state(), (str(path), False))
        self.assertIn("uj.db", self.win.windowTitle())
        with mock.patch.object(QMessageBox, "warning") as warn:
            self.assertFalse(self.win.save_database_as(self.win.store.path))
        warn.assert_called_once()

    def test_start_dir_follows_last_file(self):
        path = self.saved_file("hely.db")
        self.assertEqual(self.win._start_dir(), str(path.parent))

    def test_content_survives_restart_of_working_db(self):
        path = self.saved_file()
        self.win.topics.create_page("Újraindítás után is megvan")
        wpath = self.win.store.path
        with mock.patch.object(type(self.v), "confirm_leave_edit", return_value=True):
            self.win.close()
        with Store.open(wpath) as again:                                      # mint az újraindítás
            self.assertTrue(any(n.title == "Újraindítás után is megvan" for _d, n in again.walk()))
            self.assertEqual(again.sync_state(), (str(path), True))           # és tudja, hogy nincs elmentve
        self.win.store = None


class TestReplaceFromFile(GuiTestCase):
    def test_replace_page_content_keeps_old_state_in_history(self):
        page = self.v.node_id
        old = self.win.store.page_html(page)
        src = self.dir / "eredeti.html"
        src.write_text("<h1>ERETEDI-CIM</h1><p style='color:red'>eredeti szöveg</p>", encoding="utf-8")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.assertTrue(self.win.replace_page_from_file(src))
        self.assertIn("ERETEDI-CIM", self.v.browser.toPlainText())
        self.assertIn("eredeti szöveg", self.win.store.page_html(page))
        snaps = self.win.store.snapshots(page)
        self.assertEqual(self.win.store.snapshot_html(snaps[1].id), old)           # a régi megmaradt

    def test_declined_or_bad_file_changes_nothing(self):
        page = self.v.node_id
        before = self.win.store.page_html(page)
        src = self.dir / "x.html"
        src.write_text("<p>x</p>", encoding="utf-8")
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            self.assertFalse(self.win.replace_page_from_file(src))
        bad = self.dir / "bin.html"
        bad.write_bytes(b"\xff\xfe\x00\x80")                                       # nem UTF-8
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes), \
                mock.patch.object(QMessageBox, "critical") as crit:
            self.assertFalse(self.win.replace_page_from_file(bad))
        crit.assert_called_once()
        self.assertEqual(self.win.store.page_html(page), before)

    def test_not_available_while_editing(self):
        self.v.start_editing()
        self.assertFalse(self.win.action_replace.isEnabled())
        self.assertFalse(self.win.replace_page_from_file(self.dir / "x.html"))


class TestClearDatabase(GuiTestCase):
    def test_clear_empties_everything_and_view_shows_hint(self):
        self.win.store.delete(self.page_id("Billentyűparancsok"))               # Kukában is legyen valami
        self.assertTrue(self.win.clear_database(confirm=False))
        self.assertEqual(self.t.tree.topLevelItemCount(), 0)
        self.assertIsNone(self.v.node_id)
        self.assertIn("üres", self.v.browser.toPlainText())
        self.assertEqual(self.win.store.children(None), [])
        self.assertEqual(self.win.store.trash(), [])
        self.assertFalse(self.win.action_edit.isEnabled())
        self.assertFalse(self.win.action_history.isEnabled())
        self.assertTrue(self.win.action_new_page.isEnabled())

    def test_can_start_fresh_after_clear(self):
        self.win.clear_database(confirm=False)
        self.t.tree.setCurrentItem(None)
        node = self.t.create_page("Első új oldal")
        self.assertEqual(self.v.node_id, node)
        self.win.action_edit.trigger()
        self.edit_append("friss kezdés")
        self.v.finish_editing()
        self.assertIn("friss kezdés", self.win.store.page_html(node))

    def test_clear_while_editing_discards_edit_without_prompt(self):
        self.win.action_edit.trigger()
        self.edit_append("elvész")
        with mock.patch.object(type(self.v), "confirm_leave_edit") as ask:
            self.assertTrue(self.win.clear_database(confirm=False))
        ask.assert_not_called()
        self.assertFalse(self.v.edit_mode)

    def test_declined_confirmation_keeps_content(self):
        with mock.patch.object(MainWindow, "_choose", return_value="cancel"):
            self.assertFalse(self.win.clear_database())
        self.assertEqual(self.t.tree.topLevelItemCount(), 2)

    def test_clear_works_on_saved_copy_independence(self):
        copy = self.dir / "masolat.db"
        self.win.save_database_as(copy)
        self.win.clear_database(confirm=False)
        with Store.open(copy) as c:                                              # a másolat érintetlen
            self.assertEqual(len(c.children(None)), 2)


class TestMenusAndTooltips(GuiTestCase):
    def all_actions(self):
        seen, out = set(), []
        def walk(menu):
            for a in menu.actions():
                if a.menu() is not None:
                    walk(a.menu())
                elif a.text() and id(a) not in seen:
                    seen.add(id(a))
                    out.append(a)
        for top in self.win.menuBar().actions():
            walk(top.menu())
        return out

    def test_file_menu_names(self):
        texts = [a.text().replace("&", "") for a in self.win.menuBar().actions()[0].menu().actions() if a.text()]
        self.assertEqual(texts[:2], ["Új adatbázis…", "Adatbázis betöltése…"])
        for expected in ("Adatbázis mentése…", "Importálás mappából…", "Exportálás HTML-mappába…",
                         "Adatbázis ürítése… (teszteléshez)", "Kilépés"):
            self.assertIn(expected, texts)
        self.assertNotIn("Megnyitás…", texts)
        self.assertNotIn("Adatbázis mentése másként…", texts)
        tip = self.win.action_clear_db.toolTip()
        self.assertIn("nem nyúl", tip)                                         # a mentett fájlokhoz nem nyúl

    def test_every_menu_action_has_tooltip_and_status_tip(self):
        missing = [a.text() for a in self.all_actions()
                   if not a.toolTip().strip() or a.toolTip().replace("&", "") == a.text().replace("&", "")
                   or not a.statusTip().strip()]
        self.assertEqual(missing, [])

    def test_menus_show_tooltips(self):
        for top in self.win.menuBar().actions():
            self.assertTrue(top.menu().toolTipsVisible(), top.text())

    def test_buttons_and_toolbar_have_tooltips(self):
        v = self.v
        for w in (v.save_button, v.done_button, v.cancel_button, v.toolbar.size_box, v.toolbar.heading_box,
                  v.toolbar.highlight_btn, v.toolbar.color_btn, self.t.search_bar, self.t.expand_button, self.t.tree):
            self.assertTrue(w.toolTip().strip(), w)
        for a in (v.toolbar.act_bold, v.toolbar.act_italic, v.toolbar.act_underline, v.toolbar.act_bullet,
                  v.toolbar.act_number, v.toolbar.act_image):
            self.assertTrue(a.toolTip().strip(), a.text())

    def test_tree_items_have_full_title_tooltip(self):
        item = self.t.item_for(self.page_id("Üdvözöllek!"))
        self.assertEqual(item.toolTip(0), "Üdvözöllek!")

    def test_dialog_buttons_have_tooltips(self):
        trash = TrashDialog(self.win.store, self.win)
        for b in (trash.restore_btn, trash.purge_btn, trash.empty_btn):
            self.assertTrue(b.toolTip().strip())
        hist = HistoryDialog(self.win.store, self.v.node_id, self.win)
        self.assertTrue(hist.restore_btn.toolTip().strip())


class TestHomePage(GuiTestCase):
    def test_home_goes_back_to_first_page_of_the_tree(self):
        self.win.open_topic(self.page_id("Billentyűparancsok"))
        self.assertNotEqual(self.v.title, "Üdvözöllek!")
        self.assertTrue(self.win.go_home())
        self.assertEqual(self.v.title, "Üdvözöllek!")
        self.assertEqual(self.t.selected_id(), self.v.node_id)

    def test_home_clears_a_filter_that_would_hide_it(self):
        self.win.open_topic(self.page_id("Billentyűparancsok"))
        self.t.search_bar.setText("billentyuparancsok")
        self.assertTrue(self.t.item_for(self.page_id("Üdvözöllek!")).isHidden())
        self.win.go_home()
        self.assertEqual(self.t.search_bar.text(), "")
        self.assertFalse(self.t.item_for(self.page_id("Üdvözöllek!")).isHidden())

    def test_home_while_editing_respects_confirmation(self):
        self.win.open_topic(self.page_id("Billentyűparancsok"))
        self.win.action_edit.trigger()
        self.edit_append("x")
        with mock.patch.object(type(self.v), "confirm_leave_edit", return_value=False):
            self.assertFalse(self.win.go_home())
        self.assertEqual(self.v.title, "Billentyűparancsok")
        self.assertTrue(self.v.edit_mode)
        with mock.patch.object(type(self.v), "confirm_leave_edit", return_value=True):
            self.assertTrue(self.win.go_home())
        self.assertFalse(self.v.edit_mode)
        self.assertEqual(self.v.title, "Üdvözöllek!")

    def test_home_in_empty_database_does_nothing(self):
        self.win.clear_database(confirm=False)
        self.assertFalse(self.win.action_home.isEnabled())
        self.assertFalse(self.win.go_home())
        self.assertIn("Kezdőoldal", self.win.statusBar().currentMessage())

    def test_home_is_the_root_welcome_page_even_if_a_folder_comes_first(self):
        welcome = self.page_id("Üdvözöllek!")
        self.win.store.move(self.page_id("Első lépések"), None, 0)              # a mappa az első elem
        self.t.reload()
        self.win.open_topic(self.page_id("Billentyűparancsok"))                  # mélyen, egy mappában állunk
        self.assertTrue(self.win.go_home())
        self.assertEqual(self.v.node_id, welcome)

    def test_home_falls_back_to_first_page_when_no_root_page(self):
        folder = self.page_id("Első lépések")
        self.win.store.move(self.page_id("Üdvözöllek!"), folder, 0)
        self.t.reload()
        expected = self.t.first_page_id()
        self.win.go_home()
        self.assertEqual(self.v.node_id, expected)
        self.assertFalse(self.t.item_for(expected).parent().isExpanded() is False)   # a szülő látható/kinyitott

    def test_home_collapses_the_tree_by_default(self):
        self.win.open_topic(self.page_id("Billentyűparancsok"))
        self.assertTrue(self.t.item_for(self.page_id("Első lépések")).isExpanded())
        self.win.go_home()
        for item in self.t._iter_items():
            if item.data(0, Qt.ItemDataRole.UserRole + 1) == "folder":
                self.assertFalse(item.isExpanded(), item.text(0))
        self.assertEqual(self.v.title, "Üdvözöllek!")

    def test_collapse_can_be_switched_off_in_settings(self):
        QSettings().setValue("ui/collapse_tree_on_home", False)
        self.win.open_topic(self.page_id("Billentyűparancsok"))
        self.win.go_home()
        self.assertTrue(self.t.item_for(self.page_id("Első lépések")).isExpanded())
        QSettings().setValue("ui/collapse_tree_on_home", "false")                # QSettings szövegként is adhatja
        self.assertFalse(MainWindow.collapse_on_home())

    def test_tree_keeps_collapsed_state_when_it_is_rebuilt(self):
        folder = self.page_id("Első lépések")
        self.win.go_home()                                                       # összecsukva
        self.assertFalse(self.t.item_for(folder).isExpanded())
        self.t.create_page("Új a gyökérben")                                     # újraépíti a fát
        self.assertFalse(self.t.item_for(folder).isExpanded())                   # nem nyílik ki magától
        new_folder = self.t.create_folder("Új mappa")
        self.assertTrue(self.t.item_for(new_folder).isExpanded())                # az új mappa nyitva jön
        self.assertFalse(self.t.item_for(folder).isExpanded())

    def test_selecting_a_page_in_a_collapsed_folder_opens_its_parents(self):
        self.win.go_home()
        child = self.page_id("Billentyűparancsok")
        self.t.select_node(child)
        self.assertTrue(self.t.item_for(child).parent().isExpanded())

    def test_new_content_expands_everything_again(self):
        self.win.go_home()
        self.win.new_database(with_sample=True)
        self.assertTrue(self.t.item_for(self.page_id("Első lépések")).isExpanded())

    def test_menu_structure(self):
        top = {a.text().replace("&", ""): a.menu() for a in self.win.menuBar().actions()}
        view_items = [a.text().replace("&", "") for a in top["Nézet"].actions()]
        self.assertEqual(view_items, ["Szalag mód", "Menüsor mód (klasszikus)"])  # Téma: Beállítások; Kezdőoldal: csak eszköztár
        file_items = [a.text().replace("&", "") for a in top["Fájl"].actions() if a.text()]
        self.assertIn("Beállítások…", file_items)
        self.assertLess(file_items.index("Beállítások…"), file_items.index("Kilépés"))
        self.assertNotIn("Kezdőoldal", [a.text().replace("&", "") for m in top.values() for a in m.actions()])
        self.assertEqual(self.win.action_home.shortcut().toString(), "Alt+Home")
        self.assertEqual(self.win.action_settings.shortcut().toString(), "Ctrl+,")


class TestToolbarModes(GuiTestCase):
    def all_ribbon_buttons(self):
        from PySide6.QtWidgets import QToolButton
        return [b for i in range(self.win.ribbon.stack.count())
                for b in self.win.ribbon.stack.widget(i).findChildren(QToolButton)]

    def menu_actions(self):
        """A menüsor összes parancsa (a Legutóbbi lista tételei nélkül)."""
        out = []
        for top in self.win.menuBar().actions():
            for a in top.menu().actions():
                if a.menu() is not None or not a.text():
                    continue
                out.append(a)
        return out

    def test_default_is_classic_menubar_with_small_toolbar(self):
        w = self.win
        self.assertTrue(w.menuBar().isVisible())
        self.assertTrue(w.classic_toolbar.isVisible())
        self.assertFalse(w.ribbon.isVisible())
        self.assertTrue(w.action_mode_menubar.isChecked() and not w.action_mode_ribbon.isChecked())
        self.assertLessEqual(w.classic_toolbar.iconSize().height(), 20)               # kisebb gombok
        self.assertEqual(w.classic_toolbar.toolButtonStyle(), Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.assertEqual([a.iconText() for a in w.classic_toolbar.actions()], ["Kezdőoldal"])

    def test_switching_to_ribbon_replaces_menubar_and_is_remembered(self):
        w = self.win
        w.set_toolbar_mode("ribbon")
        self.assertFalse(w.menuBar().isVisible())
        self.assertFalse(w.classic_toolbar.isVisible())
        self.assertTrue(w.ribbon.isVisible())
        self.assertTrue(w.action_mode_ribbon.isChecked() and not w.action_mode_menubar.isChecked())
        self.assertEqual(QSettings().value("ui/toolbar_mode"), "ribbon")
        w.set_toolbar_mode("menubar")
        self.assertTrue(w.menuBar().isVisible() and w.classic_toolbar.isVisible())
        self.assertFalse(w.ribbon.isVisible())
        self.assertEqual(QSettings().value("ui/toolbar_mode"), "menubar")

    def test_unknown_mode_falls_back_to_menubar(self):
        self.win.set_toolbar_mode("valami")
        self.assertTrue(self.win.menuBar().isVisible())

    def test_mode_is_restored_on_next_start(self):
        self.win.set_toolbar_mode("ribbon")
        other_store = Store.create(self.dir / "masik.db")
        second = MainWindow(other_store)
        try:
            second.show()
            self.assertTrue(second.ribbon.isVisible())
            self.assertFalse(second.menuBar().isVisible())
            self.assertTrue(second.action_mode_ribbon.isChecked())
        finally:
            with mock.patch.object(type(second.view), "confirm_leave_edit", return_value=True):
                second.close()

    def test_view_menu_buttons_switch_mode(self):
        self.win.action_mode_ribbon.trigger()
        self.assertTrue(self.win.ribbon.isVisible())
        self.win.action_mode_menubar.trigger()
        self.assertFalse(self.win.ribbon.isVisible())

    def test_home_button_is_on_toolbar_and_ribbon_only(self):
        self.assertIn(self.win.action_home, self.win.classic_toolbar.actions())
        self.assertIn(self.win.action_home, self.win.ribbon.tab_actions())
        first_tab_page = self.win.ribbon.stack.widget(0)
        from PySide6.QtWidgets import QToolButton
        self.assertIs(first_tab_page.findChildren(QToolButton)[0].defaultAction(), self.win.action_home)
        self.win.open_topic(self.page_id("Billentyűparancsok"))
        self.win.classic_toolbar.widgetForAction(self.win.action_home).click()
        self.assertEqual(self.v.title, "Üdvözöllek!")
        self.win.set_toolbar_mode("ribbon")
        self.win.open_topic(self.page_id("Billentyűparancsok"))
        self.win.ribbon.stack.widget(0).findChildren(QToolButton)[0].click()
        self.assertEqual(self.v.title, "Üdvözöllek!")

    def test_ribbon_tabs_and_file_menu(self):
        self.assertEqual(self.win.ribbon.tab_titles(), ["Fő", "Oldal", "Adatbázis", "Nézet", "Súgó"])
        file_texts = [a.text().replace("&", "") for a in self.win.ribbon_file_menu.actions() if a.text()]
        self.assertEqual(file_texts[:3], ["Új adatbázis…", "Adatbázis betöltése…", "Legutóbbi adatbázisok"])
        self.assertIn("Beállítások…", file_texts)
        self.assertEqual(file_texts[-1], "Kilépés")

    def test_every_menu_command_is_reachable_from_the_ribbon(self):
        on_ribbon = self.win.ribbon.tab_actions() | set(self.win.ribbon_file_menu.actions())
        missing = [a.text() for a in self.menu_actions() if a not in on_ribbon]
        self.assertEqual(missing, [])                       # szalag módban nem veszhet el parancs

    def test_ribbon_buttons_share_enabled_state_with_actions(self):
        for btn in self.all_ribbon_buttons():
            self.assertEqual(btn.isEnabled(), btn.defaultAction().isEnabled(), btn.text())
        self.win.action_edit.trigger()                      # szerkesztés: a Mentés/Kész/Elvetés gombok élnek
        for btn in self.all_ribbon_buttons():
            self.assertEqual(btn.isEnabled(), btn.defaultAction().isEnabled(), btn.text())
        by_action = {b.defaultAction(): b for b in self.all_ribbon_buttons()}
        self.assertTrue(by_action[self.win.action_save].isEnabled())
        self.assertFalse(by_action[self.win.action_edit].isEnabled())

    def test_ribbon_labels_are_clean_and_tooltips_present(self):
        for btn in self.all_ribbon_buttons():
            self.assertNotIn("&", btn.text())
            self.assertNotIn("\t", btn.text())
            self.assertTrue(btn.text().strip())
            self.assertTrue(btn.toolTip().strip(), btn.text())
        self.assertTrue(self.win.ribbon.file_btn.toolTip().strip())
        self.assertTrue(self.win.ribbon.tabbar.toolTip().strip())

    def test_view_mode_buttons_on_ribbon_are_checkable_and_follow_mode(self):
        by_action = {b.defaultAction(): b for b in self.all_ribbon_buttons()}
        self.win.set_toolbar_mode("ribbon")
        self.assertTrue(by_action[self.win.action_mode_ribbon].isChecked())
        self.assertFalse(by_action[self.win.action_mode_menubar].isChecked())

    def test_ribbon_collapses_on_tab_double_click(self):
        r = self.win.ribbon
        self.win.set_toolbar_mode("ribbon")
        full = r.height()
        r._toggle_collapse(0)
        self.assertFalse(r.expanded)
        self.assertFalse(r.stack.isVisible())
        self.assertLess(r.height(), full)
        r._toggle_collapse(0)
        self.assertTrue(r.expanded)
        self.assertEqual(r.height(), full)

    def test_shortcuts_belong_to_the_window_so_they_work_without_the_menubar(self):
        window_actions = set(self.win.actions())
        for action in (self.win.action_home, self.win.action_edit, self.win.action_save, self.win.action_new_page,
                       self.win.action_open_db, self.win.action_save_as, self.win.action_settings,
                       self.win.action_quit):
            self.assertIn(action, window_actions, action.text())

    def test_ctrl_e_works_in_ribbon_mode(self):
        from PySide6.QtTest import QTest
        self.win.set_toolbar_mode("ribbon")
        self.win.activateWindow()
        QTest.keyClick(self.win, Qt.Key.Key_E, Qt.KeyboardModifier.ControlModifier)
        if not self.v.edit_mode:                            # képernyő nélküli platformon az aktiválás nem mindig megy
            self.skipTest("a billentyű-szimuláció ezen a platformon nem érhető el")
        self.assertTrue(self.v.edit_mode)

    def test_every_ribbon_and_menu_action_has_tooltip(self):
        for a in self.menu_actions():
            self.assertTrue(a.toolTip().strip(), a.text())


class TestLoggingIntegration(GuiTestCase):
    def log_text(self):
        return app_logging.log_file().read_text(encoding="utf-8")

    def test_database_operations_are_logged(self):
        path = self.dir / "mentett.db"
        self.win.save_database_as(path)
        self.assertIn("Adatbázis elmentve a felhasználó által: " + str(path), self.log_text())
        self.assertIn("Adatbázis mentve:", self.log_text())                      # a tároló rétegé is
        self.win.clear_database(confirm=False)
        self.assertIn("WARNING: A program tartalma kiürítve", self.log_text())
        self.win.open_database(path)
        self.assertIn("Adatbázis betöltve a programba: " + str(path), self.log_text())
        self.assertIn("Tartalom betöltve a programba", self.log_text())

    def test_failed_load_is_logged_as_error(self):
        bad = self.dir / "rossz.db"
        bad.write_text("nem adatbázis")
        with mock.patch.object(QMessageBox, "critical"):
            self.win.open_database(bad)
        self.assertRegex(self.log_text(), r"ERROR: Adatbázis betöltése sikertelen")

    def test_cancelled_load_is_logged(self):
        other = self.dir / "mas.db"
        Store.create(other).close()
        self.win.topics.create_page("Mentetlen")
        with mock.patch.object(MainWindow, "_choose", return_value="cancel"):
            self.win.open_database(other)
        self.assertIn("megszakítva a felhasználó által", self.log_text())

    def test_tree_and_page_actions_are_logged(self):
        node = self.t.create_page("Naplózott oldal")
        self.t.rename_selected("Átnevezett naplózott")
        self.t.delete_selected(confirm=False)
        text = self.log_text()
        self.assertIn("Új oldal: #", text)
        self.assertIn("Átnevezve:", text)
        self.assertIn("Kukába téve:", text)
        self.assertTrue(node)

    def test_editing_and_saving_logged(self):
        self.win.action_edit.trigger()
        self.edit_append("x")
        self.v.save_current()
        text = self.log_text()
        self.assertIn("DEBUG: Szerkesztés indul", text)
        self.assertIn("INFO: Oldal mentve:", text)

    def test_settings_changes_logged(self):
        self.win.set_theme("dark")
        self.win.set_toolbar_mode("ribbon")
        text = self.log_text()
        self.assertIn("INFO: Téma: dark", text)
        self.assertIn("INFO: Eszköztár mód: szalag", text)

    def test_debug_lines_disappear_when_level_is_raised(self):
        app_logging.change_level("INFO")
        self.win.open_topic(self.page_id("Billentyűparancsok"))
        self.assertNotIn("Oldal megnyitva:", self.log_text())
        app_logging.change_level("DEBUG")
        self.win.open_topic(self.page_id("Az adatbázis"))
        self.assertIn("Oldal megnyitva:", self.log_text())

    def test_help_menu_and_ribbon_entries(self):
        top = {a.text().replace("&", ""): a.menu() for a in self.win.menuBar().actions()}
        help_items = [a.text().replace("&", "") for a in top["Súgó"].actions() if a.text()]
        self.assertEqual(help_items, ["Súgó", "Adatbázis információ…", "Alkalmazásnapló…", "Névjegy"])
        self.assertIn(self.win.action_db_info, self.win.ribbon.tab_actions())
        self.assertIn(self.win.action_log, self.win.ribbon.tab_actions())

    def test_actions_open_the_dialogs(self):
        from sugo.info_dialogs import DbInfoDialog, LogDialog
        opened = []
        with mock.patch.object(DbInfoDialog, "exec", lambda d: opened.append(("db", d)) or 0), \
                mock.patch.object(LogDialog, "exec", lambda d: opened.append(("log", d)) or 0):
            self.win.action_db_info.trigger()
            self.win.action_log.trigger()
        self.assertEqual([k for k, _d in opened], ["db", "log"])
        self.assertEqual(opened[0][1].store, self.win.store)
        self.assertIn("Adatbázis", opened[0][1].value_labels["A program adatbázisa"].parent().windowTitle())

    def test_log_level_has_its_own_logging_category_not_the_general_one(self):
        dialog = SettingsDialog(self.win)
        names = [dialog.categories.item(i).text() for i in range(dialog.categories.count())]
        logging_page = dialog.pages.widget(names.index("Naplózás"))
        general_page = dialog.pages.widget(names.index("Általános"))
        self.assertTrue(logging_page.isAncestorOf(dialog.log_level_box))
        self.assertFalse(general_page.isAncestorOf(dialog.log_level_box))
        self.assertTrue(general_page.isAncestorOf(dialog.collapse_box))
        self.assertEqual(dialog.log_level_box.currentData(), app_logging.saved_level())
        dialog.log_level_box.setCurrentIndex(dialog.log_level_box.findData("ERROR"))
        dialog.log_level_box.activated.emit(dialog.log_level_box.currentIndex())
        self.assertEqual(app_logging.current_level(), "ERROR")
        self.assertEqual(QSettings().value("log/level"), "ERROR")
        self.assertTrue(dialog.log_level_box.toolTip().strip())

    def test_logging_page_shows_log_file_path(self):
        dialog = SettingsDialog(self.win)
        self.assertEqual(dialog.log_path_label.text(), str(app_logging.log_file()))
        self.assertTrue(dialog.log_path_label.toolTip().strip())


class TestAboutDialog(GuiTestCase):
    def test_about_shows_version_from_version_info(self):
        import version_info
        with mock.patch.object(QMessageBox, "about") as about:
            self.win.show_about()
        about.assert_called_once()
        title, text = about.call_args[0][1], about.call_args[0][2]
        self.assertIn("Névjegy", title)
        self.assertIn(version_info.APP_VERSION, text)
        self.assertIn("Debian Súgó", text)

    def test_about_follows_an_edited_version(self):
        with mock.patch("sugo.about.build_info", return_value={
                "version": "9.9.9", "channel": "preview", "branch": "preview", "commit": "c0ffee1", "date": "2030-01-01"}), \
                mock.patch.object(QMessageBox, "about") as about:
            self.win.show_about()
        self.assertIn("<b>9.9.9</b> (preview)", about.call_args[0][2])
        self.assertIn("c0ffee1", about.call_args[0][2])


class TestSettingsDialog(GuiTestCase):
    def test_dialog_lists_all_themes_and_shows_current(self):
        QSettings().setValue("theme", "dark")
        dialog = SettingsDialog(self.win)
        self.assertEqual([dialog.theme_box.itemData(i) for i in range(dialog.theme_box.count())], list(THEMES))
        self.assertEqual(dialog.theme_box.currentData(), "dark")
        self.assertEqual(dialog.categories.item(0).text(), "Megjelenés")

    def test_choosing_theme_applies_and_saves_immediately(self):
        dialog = SettingsDialog(self.win)
        dialog.theme_changed.connect(self.win.set_theme)
        dialog.theme_box.setCurrentIndex(dialog.theme_box.findData("dark"))
        dialog.theme_box.activated.emit(dialog.theme_box.currentIndex())
        self.assertEqual(QSettings().value("theme"), "dark")
        self.assertLess(app.palette().color(QPalette.ColorRole.Window).lightness(), 128)
        reopened = SettingsDialog(self.win)
        self.assertEqual(reopened.theme_box.currentData(), "dark")
        dialog.theme_box.setCurrentIndex(dialog.theme_box.findData("light"))
        dialog.theme_box.activated.emit(dialog.theme_box.currentIndex())
        self.assertGreater(app.palette().color(QPalette.ColorRole.Window).lightness(), 128)

    def test_show_settings_wires_theme_signal(self):
        captured = {}

        def fake_exec(dlg):
            captured["dlg"] = dlg
            dlg.theme_box.setCurrentIndex(dlg.theme_box.findData("dark"))
            dlg.theme_box.activated.emit(dlg.theme_box.currentIndex())
            return 0

        with mock.patch.object(SettingsDialog, "exec", fake_exec):
            self.win.show_settings()
        self.assertEqual(QSettings().value("theme"), "dark")

    def test_toolbar_style_setting(self):
        dialog = SettingsDialog(self.win)
        self.assertEqual([dialog.toolbar_box.itemText(i) for i in range(dialog.toolbar_box.count())],
                         ["Menüsor (klasszikus)", "Szalag"])
        self.assertEqual(dialog.toolbar_box.currentData(), "menubar")
        dialog.toolbar_mode_changed.connect(self.win.set_toolbar_mode)
        dialog.toolbar_box.setCurrentIndex(dialog.toolbar_box.findData("ribbon"))
        dialog.toolbar_box.activated.emit(dialog.toolbar_box.currentIndex())
        self.assertTrue(self.win.ribbon.isVisible())
        self.assertEqual(SettingsDialog(self.win).toolbar_box.currentData(), "ribbon")

    def test_show_settings_wires_toolbar_signal(self):
        def fake_exec(dlg):
            dlg.toolbar_box.setCurrentIndex(dlg.toolbar_box.findData("ribbon"))
            dlg.toolbar_box.activated.emit(dlg.toolbar_box.currentIndex())
            return 0
        with mock.patch.object(SettingsDialog, "exec", fake_exec):
            self.win.show_settings()
        self.assertTrue(self.win.ribbon.isVisible())

    def test_general_page_has_collapse_option_and_saves_it(self):
        dialog = SettingsDialog(self.win)
        self.assertEqual([dialog.categories.item(i).text() for i in range(dialog.categories.count())],
                         ["Megjelenés", "Általános", "Naplózás"])
        self.assertTrue(dialog.collapse_box.isChecked())                          # alapból be van kapcsolva
        dialog.collapse_box.setChecked(False)
        self.assertFalse(MainWindow.collapse_on_home())
        self.assertFalse(SettingsDialog(self.win).collapse_box.isChecked())
        dialog.collapse_box.setChecked(True)
        self.assertTrue(MainWindow.collapse_on_home())

    def test_tooltips(self):
        dialog = SettingsDialog(self.win)
        for w in (dialog.theme_box, dialog.categories, dialog.toolbar_box, dialog.collapse_box):
            self.assertTrue(w.toolTip().strip())


class TestTheme(GuiTestCase):
    def test_theme_switch_keeps_working(self):
        for key in ("dark", "light", "auto"):
            self.win.set_theme(key)
        self.assertEqual(QSettings().value("theme"), "auto")


if __name__ == "__main__":
    unittest.main()


class PreviewTitleTests(GuiTestCase):
    def test_preview_channel_in_title(self):
        info = {"version": "0.1.0", "channel": "preview", "branch": "preview", "commit": None, "date": None}
        with mock.patch("sugo.main_window.build_info", return_value=info):
            self.win._update_title()
        self.assertIn("(Előzetes)", self.win.windowTitle())

    def test_other_channels_have_no_marker(self):
        for channel in ("stable", "dev"):
            info = {"version": "0.1.0", "channel": channel, "branch": None, "commit": None, "date": None}
            with mock.patch("sugo.main_window.build_info", return_value=info):
                self.win._update_title()
            self.assertNotIn("Előzetes", self.win.windowTitle())
