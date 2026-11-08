"""Az átállás (PyQt5 -> PySide6/Qt6) maradandó védőkorlátai."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SOURCES = [p for d in ("sugo", "tests", "tools") for p in (ROOT / d).rglob("*.py")] + [ROOT / "debian-sugo.py"]


class TestNoQt5Leftovers(unittest.TestCase):
    def test_no_pyqt5_anywhere_in_the_code(self):
        offenders = [p.name for p in SOURCES
                     if p.name != "test_qt6_port.py" and re.search(r"\bPyQt5?\b|pyqtSignal", p.read_text(encoding="utf-8"))]
        self.assertEqual(offenders, [])

    def test_no_removed_qt5_idioms(self):
        pattern = re.compile(r"\.exec_\(|QT_VERSION_STR|PYQT_VERSION_STR|setFontFamily\(")
        offenders = [f"{p.name}: {m.group(0)}" for p in SOURCES if p.name != "test_qt6_port.py"
                     for m in pattern.finditer(p.read_text(encoding="utf-8"))]
        self.assertEqual(offenders, [])

    def test_qaction_comes_from_qtgui(self):
        for p in SOURCES:
            if p.name == "test_qt6_port.py":
                continue
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.startswith("from PySide6.QtWidgets import") and re.search(r"\bQAction(Group)?\b", line):
                    self.fail(f"{p.name}: a QAction a QtGui-ban van Qt6-ban: {line}")


class TestRuntime(unittest.TestCase):
    def test_pyside6_matches_the_pinned_version(self):
        import PySide6
        pinned = re.search(r"PySide6-Essentials==([\d.]+)", (ROOT / "requirements.txt").read_text(encoding="utf-8"))
        self.assertIsNotNone(pinned)
        self.assertEqual(PySide6.__version__, pinned.group(1))

    def test_shiboken_pin_matches(self):
        text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"PySide6-Essentials==([\d.]+)", text).group(1),
                         re.search(r"shiboken6==([\d.]+)", text).group(1))

    def test_qt_major_version_is_6(self):
        from PySide6.QtCore import qVersion
        self.assertTrue(qVersion().startswith("6."))

    def test_pyqt5_is_not_importable_in_the_project_environment(self):
        try:
            import PyQt5  # noqa: F401
        except ImportError:
            return
        self.skipTest("a PyQt5 még telepítve van ebben a környezetben (nem hiba, de a tiszta ellenőrzéshez töröld)")


if __name__ == "__main__":
    unittest.main()
