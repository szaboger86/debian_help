"""Az Adatbázis információ és az Alkalmazásnapló ablak tesztjei."""
import logging
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QSettings, Qt, QStandardPaths, QUrl  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication.instance() or QApplication([])
app.setOrganizationName("debian-sugo-test")
app.setApplicationName("debian-sugo-test")
QStandardPaths.setTestModeEnabled(True)

from sugo import app_logging as al  # noqa: E402
from sugo.db_info import collect_db_info, human_size, info_as_text  # noqa: E402
from sugo.info_dialogs import DbInfoDialog, LogDialog  # noqa: E402
from sugo.sample_help import populate_sample  # noqa: E402
from sugo.store import Store  # noqa: E402


class DialogTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        QSettings().clear()
        al.setup_logging("DEBUG", self.dir / "logs", console=False)
        self.store = Store.create(self.dir / "munka.db", name="Teszt DB")
        populate_sample(self.store)
        self.store.mark_synced(None)
        self.log = logging.getLogger("sugo.teszt")

    def tearDown(self):
        al.shutdown_logging()
        self.store.close()
        QSettings().clear()
        self._tmp.cleanup()

    def rows(self):
        return dict(collect_db_info(self.store, al.log_file()))


class TestDbInfoData(DialogTestCase):
    def test_human_size(self):
        self.assertEqual(human_size(0), "0 B")
        self.assertEqual(human_size(1023), "1023 B")
        self.assertEqual(human_size(2048), "2.0 KB")
        self.assertEqual(human_size(5 * 1024 * 1024), "5.0 MB")

    def test_fresh_sample_database(self):
        r = self.rows()
        self.assertEqual(r["A program adatbázisa"], str(self.dir / "munka.db"))
        self.assertEqual(r["Utoljára betöltött / mentett fájl"], "(nincs)")
        self.assertIn("Nincs fájlhoz kötve", r["Állapot"])
        self.assertEqual(r["Utolsó betöltés / mentés"], "—")
        self.assertEqual(r["Adatbázis neve"], "Teszt DB")
        self.assertEqual(r["Tartalom"], "5 oldal, 1 mappa, 0 elem a Kukában")
        self.assertEqual(r["Naplófájl"], str(al.log_file()))
        self.assertIn("1 (a program: 1)", r["Séma verzió"])

    def test_linked_file_and_sync_states(self):
        target = self.dir / "mentett.db"
        self.store.backup_to(target)
        self.store.mark_synced(target)
        r = self.rows()
        self.assertEqual(r["Utoljára betöltött / mentett fájl"], str(target))
        self.assertIn("megegyezik a fájllal", r["Állapot"])
        self.assertRegex(r["Utolsó betöltés / mentés"], r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
        self.store.add_page(None, "Új", "<p>x</p>")
        self.assertIn("Nem mentett változások", self.rows()["Állapot"])
        target.unlink()
        self.assertIn("a fájl már nem található", self.rows()["Utoljára betöltött / mentett fájl"])

    def test_unsynced_without_file_and_empty_database(self):
        self.store.add_page(None, "Mentetlen", "<p>x</p>")
        self.assertIn("még nincs .db fájlba mentve", self.rows()["Állapot"])
        self.store.clear_all()
        self.store.mark_synced(None)
        r = self.rows()
        self.assertEqual(r["Tartalom"], "0 oldal, 0 mappa, 0 elem a Kukában")
        self.assertEqual(r["Képek"], "0 db (0 B)")

    def test_counts_trash_images_and_history(self):
        page = self.store.children(None)[0].id
        self.store.delete(page)
        self.store.add_asset("k.png", "image/png", b"x" * 3000)
        r = self.rows()
        self.assertEqual(r["Tartalom"], "4 oldal, 1 mappa, 1 elem a Kukában")
        self.assertEqual(r["Képek"], "1 db (2.9 KB)")
        self.assertRegex(r["Előzmények"], r"^\d+ mentett állapot$")

    def test_text_form_has_every_row(self):
        text = info_as_text(collect_db_info(self.store, al.log_file()))
        for label, value in collect_db_info(self.store, al.log_file()):
            self.assertIn(f": {value}", text)
            self.assertIn(label, text)


class TestDbInfoDialog(DialogTestCase):
    def test_shows_all_rows_with_selectable_values(self):
        dialog = DbInfoDialog(self.store)
        self.assertEqual(dialog.windowTitle(), "Adatbázis információ")
        for label, value in dialog.rows:
            self.assertEqual(dialog.value_labels[label].text(), value)
            self.assertTrue(dialog.value_labels[label].textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse)   # kijelölhető szöveg

    def test_copy_puts_full_text_on_clipboard(self):
        dialog = DbInfoDialog(self.store)
        dialog.copy_all()
        clip = QApplication.clipboard().text()
        self.assertIn(str(self.dir / "munka.db"), clip)
        self.assertIn("A program adatbázisa", clip)

    def test_folder_buttons_open_the_right_folders(self):
        target = self.dir / "ki" / "mentett.db"
        self.store.backup_to(target)
        self.store.mark_synced(target)
        dialog = DbInfoDialog(self.store)
        self.assertTrue(dialog.file_folder_btn.isEnabled())
        with mock.patch("sugo.info_dialogs.QDesktopServices.openUrl") as opener:
            dialog.db_folder_btn.click()
            dialog.file_folder_btn.click()
        urls = [c.args[0] for c in opener.call_args_list]
        self.assertEqual(urls, [QUrl.fromLocalFile(str(self.dir)), QUrl.fromLocalFile(str(self.dir / "ki"))])

    def test_file_folder_button_disabled_without_linked_file(self):
        dialog = DbInfoDialog(self.store)
        self.assertFalse(dialog.file_folder_btn.isEnabled())

    def test_tooltips(self):
        dialog = DbInfoDialog(self.store)
        for b in (dialog.copy_btn, dialog.db_folder_btn, dialog.file_folder_btn):
            self.assertTrue(b.toolTip().strip())


class TestLogDialog(DialogTestCase):
    def test_shows_existing_log_content(self):
        self.log.info("régi esemény")
        dialog = LogDialog()
        self.assertIn("régi esemény", dialog.text_view.toPlainText())
        self.assertIn(str(al.log_file()), dialog.path_label.text())
        self.assertIn(str(al.crash_file()), dialog.crash_label.text())

    def test_live_lines_appear_and_stop_after_close(self):
        dialog = LogDialog()
        self.log.warning("élő figyelmeztetés")
        self.assertIn("élő figyelmeztetés", dialog.text_view.toPlainText())
        dialog.accept()                                                          # bezárás: lecsatlakozik
        self.log.warning("bezárás után")
        self.assertNotIn("bezárás után", dialog.text_view.toPlainText())

    def test_filter_hides_lower_levels_and_keeps_traceback_with_its_line(self):
        self.log.debug("részlet-sor")
        self.log.info("info-sor")
        self.log.warning("figyelmeztetés-sor")
        self.log.error("hiba-sor\nTraceback (most recent call last):\n  File x, line 1")
        dialog = LogDialog()
        dialog.filter_box.setCurrentIndex(dialog.filter_box.findData(30))        # WARNING és fölötte
        dialog.filter_box.activated.emit(dialog.filter_box.currentIndex())
        text = dialog.text_view.toPlainText()
        self.assertNotIn("részlet-sor", text)
        self.assertNotIn("info-sor", text)
        self.assertIn("figyelmeztetés-sor", text)
        self.assertIn("hiba-sor", text)
        self.assertIn("Traceback (most recent call last)", text)                 # a hibához tartozó sorok megmaradnak
        dialog.filter_box.setCurrentIndex(dialog.filter_box.findData(0))
        dialog.filter_box.activated.emit(dialog.filter_box.currentIndex())
        self.assertIn("részlet-sor", dialog.text_view.toPlainText())

    def test_filter_applies_to_live_lines_too(self):
        dialog = LogDialog()
        dialog.filter_box.setCurrentIndex(dialog.filter_box.findData(40))        # csak ERROR
        dialog.filter_box.activated.emit(dialog.filter_box.currentIndex())
        self.log.info("élő info")
        self.log.error("élő hiba")
        text = dialog.text_view.toPlainText()
        self.assertNotIn("élő info", text)
        self.assertIn("élő hiba", text)

    def test_level_combo_changes_what_is_logged_and_persists(self):
        dialog = LogDialog()
        self.assertEqual(dialog.level_box.currentData(), "DEBUG")                # a setUp DEBUG-ot állított
        dialog.level_box.setCurrentIndex(dialog.level_box.findData("WARNING"))
        dialog.level_box.activated.emit(dialog.level_box.currentIndex())
        self.assertEqual(al.current_level(), "WARNING")
        self.assertEqual(QSettings().value("log/level"), "WARNING")
        self.log.info("ez már nem kerül be")
        self.assertNotIn("ez már nem kerül be", al.log_file().read_text(encoding="utf-8"))
        self.assertEqual(al.saved_level(), "WARNING")

    def test_colors_levels(self):
        self.log.error("színes hiba")
        dialog = LogDialog()
        doc = dialog.text_view.document()
        found = False
        for i in range(doc.blockCount()):
            block = doc.findBlockByNumber(i)
            if "ERROR" in block.text() and "színes hiba" in block.text():
                it = block.begin()
                while not it.atEnd():
                    frag = it.fragment()
                    if frag.text() == "ERROR":
                        found = frag.charFormat().foreground().color().name() == "#d13c3c"
                    it += 1
        self.assertTrue(found)

    def test_clear_log_with_and_without_confirmation(self):
        self.log.info("törlendő sor")
        dialog = LogDialog()
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            dialog.clear_log()
        self.assertIn("törlendő sor", al.log_file().read_text(encoding="utf-8"))
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            dialog.clear_log()
        text = al.log_file().read_text(encoding="utf-8")
        self.assertNotIn("törlendő sor", text)
        self.assertIn("a naplót törölte a felhasználó", text)
        self.assertNotIn("törlendő sor", dialog.text_view.toPlainText())

    def test_empty_log_message_replaced_by_first_live_line(self):
        al.clear_log()
        dialog = LogDialog()
        self.assertIn("(a napló üres)", dialog.text_view.toPlainText())
        self.log.info("első sor")
        self.assertNotIn("(a napló üres)", dialog.text_view.toPlainText())
        self.assertIn("első sor", dialog.text_view.toPlainText())

    def test_copy_open_and_folder_buttons(self):
        self.log.info("másolandó")
        dialog = LogDialog()
        dialog.copy_btn.click()
        self.assertIn("másolandó", QApplication.clipboard().text())
        with mock.patch("sugo.info_dialogs.QDesktopServices.openUrl") as opener:
            dialog.open_btn.click()
            dialog.folder_btn.click()
        urls = [c.args[0] for c in opener.call_args_list]
        self.assertEqual(urls, [QUrl.fromLocalFile(str(al.log_file())), QUrl.fromLocalFile(str(al.log_dir()))])

    def test_refresh_rereads_file(self):
        dialog = LogDialog()
        al.shutdown_logging()                                                    # a fájlba közvetlenül írunk
        with al.log_file().open("a", encoding="utf-8") as f:
            f.write("[2026-01-01 00:00:00] INFO: kívülről írt sor  (sugo.teszt)\n")
        dialog.refresh_btn.click()
        self.assertIn("kívülről írt sor", dialog.text_view.toPlainText())

    def test_tooltips(self):
        dialog = LogDialog()
        for w in (dialog.level_box, dialog.filter_box, dialog.refresh_btn, dialog.open_btn, dialog.folder_btn,
                  dialog.copy_btn, dialog.clear_btn, dialog.path_label):
            self.assertTrue(w.toolTip().strip())


if __name__ == "__main__":
    unittest.main()
