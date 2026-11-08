"""A sugo.app_logging tesztjei."""
import logging
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QtMsgType  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])

from sugo import app_logging as al  # noqa: E402


class LoggingTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.log = logging.getLogger("sugo.teszt")
        al.setup_logging("INFO", self.dir, console=False)

    def tearDown(self):
        al.uninstall_excepthook()
        al.shutdown_logging()
        self._tmp.cleanup()

    def text(self):
        return al.log_file().read_text(encoding="utf-8")


class TestFileAndLevels(LoggingTestCase):
    def test_writes_formatted_line_to_file(self):
        self.log.info("Adatbázis betöltve: x.db")
        line = self.text().strip().splitlines()[-1]
        self.assertRegex(line, r"^\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\] INFO: Adatbázis betöltve: x\.db  \(sugo\.teszt\)$")
        self.assertEqual(al.log_file(), self.dir / "debian-sugo.log")

    def test_level_filters_what_is_written(self):
        self.log.debug("részlet")
        self.log.info("fontos")
        self.log.warning("gyanús")
        text = self.text()
        self.assertNotIn("részlet", text)
        self.assertIn("fontos", text)
        al.set_log_level("DEBUG")
        self.log.debug("most már látszik")
        self.assertIn("most már látszik", self.text())
        al.set_log_level("ERROR")
        self.log.warning("ez már nem")
        self.log.error("hiba")
        text = self.text()
        self.assertNotIn("ez már nem", text)
        self.assertIn("hiba", text)

    def test_current_level_and_names(self):
        self.assertEqual(al.current_level(), "INFO")
        al.set_log_level("WARNING")
        self.assertEqual(al.current_level(), "WARNING")
        al.set_log_level(logging.DEBUG)
        self.assertEqual(al.current_level(), "DEBUG")
        self.assertEqual(al.level_value("hibás"), logging.INFO)               # ismeretlen: INFO
        self.assertEqual(list(al.LEVELS), ["DEBUG", "INFO", "WARNING", "ERROR"])

    def test_setup_is_repeatable_without_duplicate_lines(self):
        al.setup_logging("INFO", self.dir, console=False)
        al.setup_logging("INFO", self.dir, console=False)
        self.log.info("egyszer")
        self.assertEqual(self.text().count("egyszer"), 1)

    def test_rotation_is_configured(self):
        handler = al._file_handler
        self.assertEqual(handler.maxBytes, al.MAX_BYTES)
        self.assertEqual(handler.backupCount, al.BACKUP_COUNT)

    def test_other_loggers_do_not_pollute_the_app_log(self):
        foreign = logging.getLogger("idegen.modul")
        foreign.addHandler(logging.NullHandler())
        foreign.error("nem a miénk")
        self.assertNotIn("nem a miénk", self.text() if al.log_file().exists() else "")

    def test_read_tail_limits_size_and_handles_missing_file(self):
        for i in range(400):
            self.log.info("sor %d %s", i, "x" * 50)
        full = al.read_log_text()
        tail = al.read_log_text(max_bytes=2000)
        self.assertLess(len(tail.encode("utf-8")), 2100)
        self.assertTrue(full.endswith(tail.rstrip("\n") + "\n") or tail in full)
        self.assertTrue(tail.strip().splitlines()[0].startswith("["))        # nem töredék sorral kezdődik
        al.shutdown_logging()
        al.log_file().unlink()
        self.assertEqual(al.read_log_text(), "")

    def test_clear_log_keeps_logging_into_the_same_file(self):
        self.log.info("régi")
        al.clear_log()
        self.assertEqual(self.text(), "")
        self.log.info("új")
        self.assertEqual(self.text().count("új"), 1)
        self.assertNotIn("régi", self.text())

    def test_header_line_without_level(self):
        al.log_header("=== Debian Súgó indul ===")
        self.assertRegex(self.text().strip(), r"^\[\d{4}-.*\] === Debian Súgó indul ===$")


class TestLiveSignal(LoggingTestCase):
    def test_qt_handler_emits_formatted_records_and_respects_level(self):
        got = []
        al.qt_log_handler.log_record.connect(lambda text, level: got.append((text, level)))
        self.log.debug("nem megy át")
        self.log.warning("átmegy")
        self.assertEqual(len(got), 1)
        self.assertIn("WARNING: átmegy", got[0][0])
        self.assertEqual(got[0][1], logging.WARNING)
        al.set_log_level("DEBUG")
        self.log.debug("most igen")
        self.assertEqual(len(got), 2)
        al.qt_log_handler.log_record.disconnect()

    def test_header_reaches_the_live_view_too(self):
        got = []
        al.qt_log_handler.log_record.connect(lambda text, level: got.append(text))
        al.log_header("fejléc")
        self.assertTrue(any("fejléc" in t for t in got))
        al.qt_log_handler.log_record.disconnect()


class TestExceptionsAndQtMessages(LoggingTestCase):
    def test_excepthook_logs_traceback_and_writes_crash_log(self):
        original = mock.Mock()
        with mock.patch.object(sys, "excepthook", original):
            al.install_excepthook()
            try:
                raise ValueError("teszt-hiba")
            except ValueError:
                sys.excepthook(*sys.exc_info())
            al.uninstall_excepthook()
        self.assertIn("CRITICAL: Kezeletlen kivétel", self.text())
        self.assertIn("ValueError: teszt-hiba", self.text())
        self.assertIn("ValueError: teszt-hiba", al.crash_file().read_text(encoding="utf-8"))
        original.assert_called_once()                                          # az eredeti hook is lefut

    def test_install_excepthook_is_idempotent_and_restores(self):
        before = sys.excepthook
        al.install_excepthook()
        hook = sys.excepthook
        al.install_excepthook()
        self.assertIs(sys.excepthook, hook)
        al.uninstall_excepthook()
        self.assertIs(sys.excepthook, before)

    def test_qt_messages_go_to_the_log_with_mapped_levels(self):
        al.qt_message_handler(QtMsgType.QtWarningMsg, None, "valami Qt figyelmeztetés")
        al.qt_message_handler(QtMsgType.QtCriticalMsg, None, "Qt hiba")
        text = self.text()
        self.assertIn("WARNING: valami Qt figyelmeztetés  (sugo.qt)", text)
        self.assertIn("ERROR: Qt hiba", text)

    def test_harmless_wayland_warning_is_swallowed(self):
        al.qt_message_handler(QtMsgType.QtWarningMsg, None, "qt.qpa.wayland: Wayland does not support QWindow::requestActivate()")
        self.assertNotIn("requestActivate", self.text() if al.log_file().exists() else "")


if __name__ == "__main__":
    unittest.main()


class SettingsPathTests(unittest.TestCase):
    def test_settings_file_reported_and_writable(self):
        from sugo import app_logging as al
        path = al.settings_file()
        self.assertTrue(str(path).endswith(".conf") or path.suffix != "")
        self.assertIsInstance(al.settings_writable(), bool)
