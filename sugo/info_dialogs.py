"""Adatbázis információ és Alkalmazásnapló ablakok (Súgó menü)."""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
    QPushButton, QVBoxLayout,
)

from . import app_logging as al
from .db_info import collect_db_info, info_as_text
from .store import Store


def _open_path(path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class DbInfoDialog(QDialog):
    """Hol van az adatbázis, melyik fájllal egyezik, mi van benne."""

    def __init__(self, store: Store, parent=None):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("Adatbázis információ")

        layout = QVBoxLayout(self)
        intro = QLabel(
            "A program a tartalmát egy saját adatbázisban őrzi. A .db fájl betöltése ebbe másolja a tartalmat, "
            "a mentés kiírja belőle: a fájlok csak mentéskor változnak.", self)
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.rows = collect_db_info(store, al.log_file(), al.settings_file())
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.value_labels: dict[str, QLabel] = {}
        for label, value in self.rows:
            val = QLabel(value, self)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            val.setWordWrap(True)
            self.value_labels[label] = val
            name = QLabel(label + ":", self)
            form.addRow(name, val)
        layout.addLayout(form)
        layout.addStretch(1)

        row = QHBoxLayout()
        self.copy_btn = QPushButton("Másolás", self)
        self.copy_btn.setToolTip("Az ablak teljes tartalmának másolása a vágólapra (hibajelentéshez)")
        self.copy_btn.clicked.connect(self.copy_all)
        self.db_folder_btn = QPushButton("Adatbázis mappája", self)
        self.db_folder_btn.setToolTip("A program adatbázisát tartalmazó mappa megnyitása a fájlkezelőben")
        self.db_folder_btn.clicked.connect(lambda: _open_path(self.store.path.parent))
        self.file_folder_btn = QPushButton("Betöltött fájl mappája", self)
        self.file_folder_btn.setToolTip("Az utoljára betöltött vagy mentett .db fájl mappájának megnyitása")
        self.file_folder_btn.clicked.connect(self.open_file_folder)
        file = store.sync_info()["file"]
        self.file_folder_btn.setEnabled(bool(file) and Path(file).parent.is_dir())
        close_btn = QPushButton("Bezár", self)
        close_btn.setToolTip("Az ablak bezárása")
        close_btn.clicked.connect(self.accept)
        for b in (self.copy_btn, self.db_folder_btn, self.file_folder_btn):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(close_btn)
        layout.addLayout(row)
        # a hosszú útvonalak tördelődnek: a magasságot a szélességhez igazítjuk, hogy semmi ne vágódjon le
        width = 820
        self.resize(width, max(380, layout.totalHeightForWidth(width)))

    def info_text(self) -> str:
        return info_as_text(self.rows)

    def copy_all(self) -> None:
        QApplication.clipboard().setText(self.info_text())

    def open_file_folder(self) -> None:
        file = self.store.sync_info()["file"]
        if file and Path(file).parent.is_dir():
            _open_path(Path(file).parent)


# ----------------------------------------------------------------------
LEVEL_COLORS = {
    "DEBUG": "#8b8f96",
    "INFO": "#2e9e4f",
    "WARNING": "#d98a1d",
    "ERROR": "#d13c3c",
    "CRITICAL": "#d13c3c",
}
_LEVEL_VALUE = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}
# "[2026-11-08 12:00:00] INFO: szöveg  (sugo.modul)" -> előtag | szint | a többi
_LINE = re.compile(r"^(\[.*?\]\s*)(DEBUG|INFO|WARNING|ERROR|CRITICAL)(:.*)$")

FILTERS = [("Minden sor", 0), ("INFO és fölötte", 20), ("WARNING és fölötte", 30), ("Csak ERROR", 40)]


class LogDialog(QDialog):
    """A naplófájl tartalma élőben frissülve, szint szerint színezve és szűrhetően."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Alkalmazásnapló")
        self.resize(980, 620)
        self._last_visible = True
        self._connected = False

        layout = QVBoxLayout(self)
        self.path_label = QLabel(f"Naplófájl: {al.log_file()}", self)
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.path_label.setToolTip("A naplófájl helye (a program indulásakor jön létre, rotálva: 1 MB × 5)")
        layout.addWidget(self.path_label)
        self.settings_label = QLabel(f"Beállítások fájlja: {al.settings_file()}", self)
        self.settings_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.settings_label.setToolTip("Innen olvassa és ide menti a program a beállításait (téma, eszköztár-mód stb.)")
        layout.addWidget(self.settings_label)
        self.crash_label = QLabel(f"Súlyos hiba esetén ide is: {al.crash_file()}", self)
        self.crash_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.crash_label)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Naplózási szint:", self))
        self.level_box = QComboBox(self)
        for name, (_value, label) in al.LEVELS.items():
            self.level_box.addItem(label, name)
        self.level_box.setCurrentIndex(max(0, self.level_box.findData(al.current_level())))
        self.level_box.setToolTip(
            "Ennél fontosabb vagy ugyanilyen szintű események kerülnek a naplóba (a fájlba és ide is).\n"
            "Hibakereséshez válaszd a DEBUG-ot, normál használathoz az INFO elég. A beállítás megmarad.")
        self.level_box.activated.connect(self._on_level_chosen)
        controls.addWidget(self.level_box, 1)
        controls.addSpacing(16)
        controls.addWidget(QLabel("Megjelenítés:", self))
        self.filter_box = QComboBox(self)
        for label, value in FILTERS:
            self.filter_box.addItem(label, value)
        self.filter_box.setToolTip("Csak a megjelenített sorokat szűri, a fájlba mindent ír, ami a szintnek megfelel.")
        self.filter_box.activated.connect(lambda _i: self.reload_log())
        controls.addWidget(self.filter_box)
        layout.addLayout(controls)

        self.text_view = QPlainTextEdit(self)
        self.text_view.setReadOnly(True)
        self.text_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        mono = QFont("Monospace")
        mono.setStyleHint(QFont.StyleHint.TypeWriter)
        self.text_view.setFont(mono)
        layout.addWidget(self.text_view, 1)

        row = QHBoxLayout()
        self.refresh_btn = QPushButton("Frissítés", self)
        self.refresh_btn.setToolTip("A naplófájl újraolvasása")
        self.refresh_btn.clicked.connect(self.reload_log)
        self.open_btn = QPushButton("Naplófájl megnyitása", self)
        self.open_btn.setToolTip("A naplófájl megnyitása az alapértelmezett szerkesztővel")
        self.open_btn.clicked.connect(self.open_log_file)
        self.folder_btn = QPushButton("Mappa megnyitása", self)
        self.folder_btn.setToolTip("A naplófájlt tartalmazó mappa megnyitása a fájlkezelőben")
        self.folder_btn.clicked.connect(lambda: _open_path(al.log_dir()))
        self.copy_btn = QPushButton("Másolás", self)
        self.copy_btn.setToolTip("A megjelenített napló másolása a vágólapra")
        self.copy_btn.clicked.connect(self.copy_all)
        self.clear_btn = QPushButton("Napló törlése", self)
        self.clear_btn.setToolTip("A naplófájl tartalmának törlése (nem vonható vissza)")
        self.clear_btn.clicked.connect(self.clear_log)
        close_btn = QPushButton("Bezárás", self)
        close_btn.setToolTip("Az ablak bezárása")
        close_btn.clicked.connect(self.accept)
        for b in (self.refresh_btn, self.open_btn, self.folder_btn, self.copy_btn, self.clear_btn):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(close_btn)
        layout.addLayout(row)

        self.reload_log()
        al.qt_log_handler.log_record.connect(self._on_live_record)
        self._connected = True
        self.finished.connect(self._disconnect)

    # --- megjelenítés ---------------------------------------------------
    def _min_level(self) -> int:
        return self.filter_box.currentData()

    def reload_log(self) -> None:
        self.text_view.clear()
        self._last_visible = True
        text = al.read_log_text()
        if not text.strip():
            self.text_view.setPlainText("(a napló üres)")
            self._empty_shown = True
            return
        self._empty_shown = False
        for line in text.splitlines():
            self._append_line(line)

    def _append_line(self, line: str, levelno: int | None = None) -> None:
        match = _LINE.match(line)
        if match:
            level = match.group(2)
            value = _LEVEL_VALUE[level]
            self._last_visible = value >= self._min_level()
        else:                                           # fejléc, traceback-sor: az előző sor sorsát követi
            level, value = None, levelno
        if not self._last_visible:
            return
        cursor = self.text_view.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        plain = QTextCharFormat()
        if match:
            cursor.insertText(match.group(1), plain)
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(LEVEL_COLORS[level]))
            if level in ("ERROR", "CRITICAL"):
                fmt.setFontWeight(QFont.Weight.Bold)
            cursor.insertText(level, fmt)
            cursor.insertText(match.group(3) + "\n", plain)
        else:
            cursor.insertText(line + "\n", plain)
        self.text_view.setTextCursor(cursor)
        self.text_view.ensureCursorVisible()

    def _on_live_record(self, message: str, levelno: int) -> None:
        if getattr(self, "_empty_shown", False):
            self.text_view.clear()
            self._empty_shown = False
        for line in message.split("\n"):
            self._append_line(line, levelno)

    # --- gombok ---------------------------------------------------------
    def _on_level_chosen(self, index: int) -> None:
        al.change_level(self.level_box.itemData(index))

    def open_log_file(self) -> None:
        path = al.log_file()
        _open_path(path if path.exists() else path.parent)

    def copy_all(self) -> None:
        QApplication.clipboard().setText(self.text_view.toPlainText())

    def clear_log(self, confirm: bool = True) -> None:
        if confirm and QMessageBox.question(
                self, "Napló törlése", "Törlöd a naplófájl teljes tartalmát? Ez nem vonható vissza.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        al.clear_log()
        al.log_header("--- a naplót törölte a felhasználó ---")
        self.reload_log()

    def _disconnect(self, _result=0) -> None:
        if self._connected:
            try:
                al.qt_log_handler.log_record.disconnect(self._on_live_record)
            except TypeError:
                pass
            self._connected = False
