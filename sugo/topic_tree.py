"""Bal oldali panel: keresősáv + témafa."""
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem,
    QTreeWidgetItemIterator, QVBoxLayout, QWidget,
)

from .content import CONTENT_TREE


class TopicTree(QWidget):
    """Hierarchikus témafa szűrővel. Kattintásra topic_chosen(Path, cím) jelet küld."""

    topic_chosen = pyqtSignal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.search_bar = QLineEdit(self)
        self.search_bar.setPlaceholderText("Keresés...")
        self.search_bar.textChanged.connect(self.filter_list)
        layout.addWidget(self.search_bar)

        self.expand_button = QPushButton("Kibontás", self)
        self.expand_button.clicked.connect(self.expand_all)
        layout.addWidget(self.expand_button)

        self.tree = QTreeWidget(self)
        self.tree.setHeaderLabels(["Témakörök"])
        self.tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tree)

        self._build_tree(self.tree, CONTENT_TREE)
        self.expand_all()

    # --- felépítés ---------------------------------------------------
    def _build_tree(self, parent_item, data):
        for key, value in data.items():
            item = QTreeWidgetItem(parent_item, [key])
            if isinstance(value, dict):
                self._build_tree(item, value)       # kategória
            else:
                item.setData(0, Qt.UserRole, value)  # levél: Path

    def expand_all(self):
        self.tree.expandAll()

    # --- kijelölés ---------------------------------------------------
    def _on_item_clicked(self, item, column=None):
        path = item.data(0, Qt.UserRole)
        if isinstance(path, Path):
            self.topic_chosen.emit(path, item.text(0))
        else:
            item.setExpanded(not item.isExpanded())

    def select_path(self, path):
        it = QTreeWidgetItemIterator(self.tree)
        while it.value():
            if it.value().data(0, Qt.UserRole) == path:
                self.tree.setCurrentItem(it.value())
                return
            it += 1

    def title_for(self, path):
        it = QTreeWidgetItemIterator(self.tree)
        while it.value():
            if it.value().data(0, Qt.UserRole) == path:
                return it.value().text(0)
            it += 1
        return path.stem

    # --- szűrés ------------------------------------------------------
    def filter_list(self, text):
        search_text = text.lower()
        root = self.tree.invisibleRootItem()
        for i in range(root.childCount()):
            item = root.child(i)
            item.setHidden(not self._filter_subtree(item, search_text))

    def _filter_subtree(self, item, search_text):
        is_match = search_text in item.text(0).lower()

        for i in range(item.childCount()):
            if self._filter_subtree(item.child(i), search_text):
                is_match = True
                item.setExpanded(True)

        # levélnél a fájl tartalmában is keresünk
        path = item.data(0, Qt.UserRole)
        if not is_match and isinstance(path, Path):
            try:
                if search_text in path.read_text(encoding="utf-8").lower():
                    is_match = True
            except (OSError, UnicodeDecodeError):
                pass

        if not is_match:
            item.setExpanded(False)
        item.setHidden(not is_match)
        return is_match
