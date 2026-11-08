"""Kuka és előzmények párbeszédablakok."""
from __future__ import annotations

import logging
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSplitter,
    QStyle, QVBoxLayout,
)

from .document_view import StoreBrowser
from .store import Store, StoreError


log = logging.getLogger(__name__)


def local_time(iso: str) -> str:
    """UTC ISO időbélyeg -> helyi idő olvasható formában."""
    try:
        return datetime.fromisoformat(iso).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return iso or ""


class TrashDialog(QDialog):
    """A Kuka: visszaállítás, végleges törlés, ürítés."""

    changed = Signal()          # a fa szerkezete változott (visszaállítás/törlés)

    def __init__(self, store: Store, parent=None):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("Kuka")
        self.resize(520, 380)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("A törölt oldalak és mappák (a mappák a tartalmukkal együtt):"))
        self.list = QListWidget(self)
        self.list.itemSelectionChanged.connect(self._update_buttons)
        self.list.itemDoubleClicked.connect(lambda _i: self.restore_selected())
        layout.addWidget(self.list, 1)

        row = QHBoxLayout()
        self.restore_btn = QPushButton("Visszaállítás", self)
        self.restore_btn.setToolTip("A kijelölt elem visszaállítása a témafába (dupla kattintással is)")
        self.restore_btn.clicked.connect(self.restore_selected)
        self.purge_btn = QPushButton("Végleges törlés", self)
        self.purge_btn.setToolTip("A kijelölt elem végleges törlése az előzményeivel együtt (nem vonható vissza)")
        self.purge_btn.clicked.connect(self.purge_selected)
        self.empty_btn = QPushButton("Kuka ürítése", self)
        self.empty_btn.setToolTip("A Kuka összes elemének végleges törlése (nem vonható vissza)")
        self.empty_btn.clicked.connect(self.empty_trash)
        close_btn = QPushButton("Bezár", self)
        close_btn.setToolTip("Az ablak bezárása")
        close_btn.clicked.connect(self.accept)
        for b in (self.restore_btn, self.purge_btn, self.empty_btn):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(close_btn)
        layout.addLayout(row)
        self.refresh()

    def refresh(self) -> None:
        self.list.clear()
        style = self.style()
        for node in self.store.trash():
            item = QListWidgetItem(
                style.standardIcon(QStyle.StandardPixmap.SP_DirIcon if node.is_folder else QStyle.StandardPixmap.SP_FileIcon),
                f"{node.title}    (törölve: {local_time(node.deleted_at)})")
            item.setData(Qt.ItemDataRole.UserRole, node.id)
            self.list.addItem(item)
        self._update_buttons()

    def _update_buttons(self) -> None:
        has_sel = bool(self.list.selectedItems())
        self.restore_btn.setEnabled(has_sel)
        self.purge_btn.setEnabled(has_sel)
        self.empty_btn.setEnabled(self.list.count() > 0)

    def _selected_id(self) -> int | None:
        items = self.list.selectedItems()
        return items[0].data(Qt.ItemDataRole.UserRole) if items else None

    def restore_selected(self) -> None:
        node_id = self._selected_id()
        if node_id is None:
            return
        self.store.restore(node_id)
        self.refresh()
        self.changed.emit()

    def purge_selected(self, confirm: bool = True) -> None:
        node_id = self._selected_id()
        if node_id is None:
            return
        if confirm and QMessageBox.question(
                self, "Végleges törlés",
                "Véglegesen törlöd a kijelölt elemet? Ez nem vonható vissza.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.store.purge(node_id)
        self.refresh()
        self.changed.emit()

    def empty_trash(self, confirm: bool = True) -> None:
        if confirm and QMessageBox.question(
                self, "Kuka ürítése", "Véglegesen töröl minden elemet a Kukából. Folytatod?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.store.empty_trash()
        log.warning("A Kuka kiürítve")
        self.refresh()
        self.changed.emit()


class HistoryDialog(QDialog):
    """Egy oldal korábbi (mentett) állapotai, előnézettel és visszaállítással."""

    def __init__(self, store: Store, node_id: int, parent=None):
        super().__init__(parent)
        self.store = store
        self.node_id = node_id
        self.restored = False
        self.setWindowTitle(f"Korábbi állapotok – {store.get_node(node_id).title}")
        self.resize(820, 480)

        layout = QVBoxLayout(self)
        split = QSplitter(Qt.Orientation.Horizontal, self)
        self.list = QListWidget(split)
        self.list.currentRowChanged.connect(self._on_row)
        self.preview = StoreBrowser(split)
        self.preview.store = store
        split.addWidget(self.list)
        split.addWidget(self.preview)
        split.setStretchFactor(1, 1)
        layout.addWidget(split, 1)

        row = QHBoxLayout()
        self.restore_btn = QPushButton("Visszaállítás erre", self)
        self.restore_btn.setToolTip("Az oldal visszaállítása a kijelölt korábbi állapotra. Új mentésként kerül be, "
                                    "a mostani állapot sem vész el.")
        self.restore_btn.clicked.connect(self.restore_selected)
        close_btn = QPushButton("Bezár", self)
        close_btn.setToolTip("Az ablak bezárása változtatás nélkül")
        close_btn.clicked.connect(self.reject)
        row.addWidget(self.restore_btn)
        row.addStretch(1)
        row.addWidget(close_btn)
        layout.addLayout(row)

        self.snapshots = store.snapshots(node_id)
        for i, snap in enumerate(self.snapshots):
            label = local_time(snap.saved_at) + ("   (jelenlegi)" if i == 0 else "")
            self.list.addItem(label)
        if self.snapshots:
            self.list.setCurrentRow(0)
        else:
            self.preview.setHtml("<p><i>Ehhez az oldalhoz még nincs mentett előzmény.</i></p>")
            self.restore_btn.setEnabled(False)

    def _on_row(self, row: int) -> None:
        if 0 <= row < len(self.snapshots):
            self.preview.setHtml(self.store.snapshot_html(self.snapshots[row].id))
            self.restore_btn.setEnabled(row > 0)      # a legfrissebb a jelenlegi állapot

    def restore_selected(self) -> None:
        row = self.list.currentRow()
        if row <= 0 or row >= len(self.snapshots):
            return
        try:
            self.store.restore_snapshot(self.snapshots[row].id)
        except StoreError as e:
            QMessageBox.warning(self, "Visszaállítás", str(e))
            return
        self.restored = True
        log.info("Oldal visszaállítva korábbi állapotra: #%s (előzmény #%s)", self.node_id,
                 self.snapshots[row].id)
        self.accept()
