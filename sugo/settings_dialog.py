"""Beállítások ablak. Kategóriák: Megjelenés (téma, eszköztár stílusa), Általános (kezdőoldal) és Naplózás (naplózási szint).
A tálcaikon, a háttérben futás és a gyorskereső később kerül az Általánosba."""
from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QListWidget, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import app_logging
from .config import THEMES

TOOLBAR_MODES = {
    "menubar": "Menüsor (klasszikus)",
    "ribbon": "Szalag",
}


class SettingsDialog(QDialog):
    """A beállítások azonnal érvénybe lépnek és mentődnek (QSettings); a Bezár csak az ablakot zárja."""

    theme_changed = Signal(str)
    toolbar_mode_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Beállítások")
        self.resize(620, 340)

        root = QVBoxLayout(self)
        body = QHBoxLayout()
        root.addLayout(body, 1)

        self.categories = QListWidget(self)
        self.categories.setFixedWidth(150)
        self.categories.setToolTip("A beállítások kategóriái")
        self.pages = QStackedWidget(self)
        body.addWidget(self.categories)
        body.addWidget(self.pages, 1)

        self._add_category("Megjelenés", self._build_appearance_page())
        self._add_category("Általános", self._build_general_page())
        self._add_category("Naplózás", self._build_logging_page())
        self.categories.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.categories.setCurrentRow(0)

        row = QHBoxLayout()
        row.addStretch(1)
        close_btn = QPushButton("Bezár", self)
        close_btn.setToolTip("Az ablak bezárása (a módosítások már érvényben vannak)")
        close_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        root.addLayout(row)

    def _add_category(self, name: str, page: QWidget) -> None:
        self.categories.addItem(name)
        self.pages.addWidget(page)

    def _build_appearance_page(self) -> QWidget:
        page = QWidget(self)
        form = QFormLayout(page)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.theme_box = QComboBox(page)
        for key, label in THEMES.items():
            self.theme_box.addItem(label, key)
        current = QSettings().value("theme", "auto")
        index = self.theme_box.findData(current)
        self.theme_box.setCurrentIndex(index if index >= 0 else 0)
        self.theme_box.setToolTip("A program megjelenése: világos, sötét vagy a rendszerhez igazodó.")
        self.theme_box.activated.connect(self._on_theme_chosen)
        label = QLabel("Téma:", page)
        label.setToolTip(self.theme_box.toolTip())
        form.addRow(label, self.theme_box)

        self.toolbar_box = QComboBox(page)
        for key, text in TOOLBAR_MODES.items():
            self.toolbar_box.addItem(text, key)
        mode = str(QSettings().value("ui/toolbar_mode", "menubar"))
        index = self.toolbar_box.findData(mode)
        self.toolbar_box.setCurrentIndex(index if index >= 0 else 0)
        self.toolbar_box.setToolTip(
            "Menüsor: klasszikus menük, alatta kis gombos eszköztár.\n"
            "Szalag: modern, Office-szerű szalag a menüsor helyett.\n"
            "A választást a program megjegyzi; a Nézet menüből is váltható.")
        self.toolbar_box.activated.connect(self._on_toolbar_chosen)
        tlabel = QLabel("Eszköztár:", page)
        tlabel.setToolTip(self.toolbar_box.toolTip())
        form.addRow(tlabel, self.toolbar_box)
        return page

    def _build_general_page(self) -> QWidget:
        page = QWidget(self)
        form = QFormLayout(page)
        self.collapse_box = QCheckBox("A Kezdőoldal gomb összecsukja a témafát", page)
        value = QSettings().value("ui/collapse_tree_on_home", True)
        self.collapse_box.setChecked(value not in (False, "false", "0", 0))
        self.collapse_box.setToolTip(
            "Bekapcsolva a Kezdőoldalra lépéskor a témafa mappái bezáródnak (csak a fő kategóriák látszanak).")
        self.collapse_box.toggled.connect(
            lambda on: QSettings().setValue("ui/collapse_tree_on_home", on))
        form.addRow(self.collapse_box)
        return page

    def _on_theme_chosen(self, index: int) -> None:
        self.theme_changed.emit(self.theme_box.itemData(index))

    def _on_toolbar_chosen(self, index: int) -> None:
        self.toolbar_mode_changed.emit(self.toolbar_box.itemData(index))

    def _build_logging_page(self) -> QWidget:
        """Naplózás: a szint most itt állítható; ide kerülhet később minden további naplózási beállítás."""
        page = QWidget(self)
        form = QFormLayout(page)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.log_level_box = QComboBox(page)
        for name, (_value, label) in app_logging.LEVELS.items():
            self.log_level_box.addItem(label, name)
        self.log_level_box.setCurrentIndex(max(0, self.log_level_box.findData(app_logging.saved_level())))
        self.log_level_box.setToolTip(
            "Mi kerüljön a naplóba (Súgó → Alkalmazásnapló). Normál használathoz az INFO elég, "
            "hibakereséshez a DEBUG. Azonnal érvénybe lép és megmarad.")
        self.log_level_box.activated.connect(
            lambda i: app_logging.change_level(self.log_level_box.itemData(i)))
        label = QLabel("Naplózási szint:", page)
        label.setToolTip(self.log_level_box.toolTip())
        form.addRow(label, self.log_level_box)

        path_label = QLabel(str(app_logging.log_file()), page)
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path_label.setWordWrap(True)
        path_label.setToolTip("A naplófájl helye. A tartalma a Súgó → Alkalmazásnapló ablakban nézhető meg.")
        self.log_path_label = path_label
        form.addRow(QLabel("Naplófájl:", page), path_label)
        return page
