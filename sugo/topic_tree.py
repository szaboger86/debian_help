"""Bal oldali panel: keresősáv + témafa az adatbázisból (új/átnevezés/törlés/húzás)."""
from __future__ import annotations

import logging

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QInputDialog, QLineEdit, QMenu, QMessageBox, QPushButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .icons import tree_icon
from .store import Store, StoreError
from .theme import effective_dark

log = logging.getLogger(__name__)

ID_ROLE = Qt.ItemDataRole.UserRole
KIND_ROLE = Qt.ItemDataRole.UserRole + 1


class _Tree(QTreeWidget):
    """Húzás kezelése: a mozgatást nem a widget, hanem az adatbázis végzi (dropped jel)."""

    dropped = Signal(int, object, int)      # húzott elem, cél elem (vagy None), ejtési pozíció

    def dropEvent(self, event):
        dragged = self.currentItem()
        target = self.itemAt(event.pos())
        pos = int(self.dropIndicatorPosition())
        event.ignore()                           # a fát mi építjük újra az adatbázisból
        if dragged is not None:
            self.dropped.emit(dragged.data(0, ID_ROLE),
                              target.data(0, ID_ROLE) if target is not None else None, pos)


class TopicTree(QWidget):
    """Hierarchikus témafa szűrővel. Oldalra kattintva topic_chosen(node_id) jelet küld."""

    topic_chosen = Signal(int)
    changed = Signal()                       # a fa szerkezete / címei változtak
    message = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.store: Store | None = None
        self._set_icons(effective_dark())
        self.delete_guard = lambda node_id: True   # a főablak állítja: szerkesztés közbeni védelem

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.search_bar = QLineEdit(self)
        self.search_bar.setPlaceholderText("Keresés...")
        self.search_bar.setClearButtonEnabled(True)
        self.search_bar.setToolTip("Keresés az oldalak címében és szövegében (ékezetek nélkül is). "
                                   "Csak a találatok és a szülő mappáik látszanak.")
        self.search_bar.textChanged.connect(self.set_filter)
        layout.addWidget(self.search_bar)

        self.expand_button = QPushButton("Kibontás", self)
        self.expand_button.setToolTip("A teljes témafa kibontása")
        self.expand_button.clicked.connect(self.expand_all)
        layout.addWidget(self.expand_button)

        self.tree = _Tree(self)
        self.tree.setHeaderLabels(["Témakörök"])
        self.tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.tree.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.itemActivated.connect(self._on_item_clicked)
        self.tree.dropped.connect(self._on_dropped)
        self.tree.setToolTip("Kattints egy oldalra a megnyitásához. Jobb klikk: új oldal/mappa, átnevezés, "
                             "törlés. Húzással átrendezheted a fát.")
        self.tree.installEventFilter(self)
        layout.addWidget(self.tree)

    # ------------------------------------------------------------------
    # Betöltés
    # ------------------------------------------------------------------
    def set_store(self, store: Store | None) -> None:
        self.store = store
        self.search_bar.blockSignals(True)
        self.search_bar.clear()
        self.search_bar.blockSignals(False)
        self.reload(fresh=True)

    def _folder_states(self) -> tuple[set[int], set[int]]:
        """(kibontott mappák, az összes mappa) azonosítói a jelenlegi fában."""
        expanded, known = set(), set()
        for item in self._iter_items():
            if item.data(0, KIND_ROLE) == "folder":
                known.add(item.data(0, ID_ROLE))
                if item.isExpanded():
                    expanded.add(item.data(0, ID_ROLE))
        return expanded, known

    def reload(self, select_id: int | None = None, fresh: bool = False) -> None:
        """A fa újraépítése az adatbázisból (a szűrő megmarad). A mappák ki-/becsukott állapotát
        megőrzi (az új mappák kibontva jönnek); fresh=True: minden mappa kibontva (új tartalom)."""
        expanded, known = (set(), set()) if fresh else self._folder_states()
        self.tree.blockSignals(True)
        self.tree.clear()
        if self.store is not None:
            self._build(self.tree.invisibleRootItem(), None)
        if fresh or not known:
            self.tree.expandAll()
        else:
            for item in self._iter_items():
                if item.data(0, KIND_ROLE) == "folder":
                    node_id = item.data(0, ID_ROLE)
                    item.setExpanded(node_id in expanded or node_id not in known)
        self.tree.blockSignals(False)
        if select_id is not None:
            self.select_node(select_id)
        if self.search_bar.text().strip():
            self.set_filter(self.search_bar.text())

    def _set_icons(self, dark: bool) -> None:
        self._folder_icon = tree_icon(True, dark)
        self._page_icon = tree_icon(False, dark)

    def refresh_icons(self, dark: bool | None = None) -> None:
        """Témaváltáskor: a mappa-/oldalikonok újraszínezése a meglévő elemeken."""
        self._set_icons(effective_dark() if dark is None else dark)
        for item in self._iter_items():
            item.setIcon(0, self._folder_icon if item.data(0, KIND_ROLE) == "folder" else self._page_icon)

    def _build(self, parent_item, parent_id) -> None:
        for node in self.store.children(parent_id):
            item = QTreeWidgetItem(parent_item, [node.title])
            item.setData(0, ID_ROLE, node.id)
            item.setData(0, KIND_ROLE, node.kind)
            item.setToolTip(0, node.title)           # a hosszú, levágott címek teljes szövege
            item.setIcon(0, self._folder_icon if node.is_folder else self._page_icon)
            if node.is_folder:
                self._build(item, node.id)

    def expand_all(self) -> None:
        self.tree.expandAll()

    # ------------------------------------------------------------------
    # Elemek keresése / kijelölése
    # ------------------------------------------------------------------
    def _iter_items(self):
        stack = [self.tree.invisibleRootItem()]
        while stack:
            parent = stack.pop()
            for i in range(parent.childCount()):
                child = parent.child(i)
                yield child
                stack.append(child)

    def item_for(self, node_id: int) -> QTreeWidgetItem | None:
        for item in self._iter_items():
            if item.data(0, ID_ROLE) == node_id:
                return item
        return None

    def select_node(self, node_id: int | None) -> None:
        item = self.item_for(node_id) if node_id is not None else None
        if item is not None:
            parent = item.parent()
            while parent is not None:                   # a kijelölt elem mindig látható legyen
                parent.setExpanded(True)
                parent = parent.parent()
            self.tree.setCurrentItem(item)
        else:
            self.tree.setCurrentItem(None)

    def selected_id(self) -> int | None:
        item = self.tree.currentItem()
        return item.data(0, ID_ROLE) if item is not None else None

    def home_page_id(self) -> int | None:
        """A Kezdőoldal: a gyökér első oldala (pl. az Üdvözöllek!), ennek hiányában a fa első oldala."""
        if self.store is None:
            return None
        for node in self.store.children(None):
            if not node.is_folder:
                return node.id
        return self.first_page_id()

    def collapse_all(self) -> None:
        """Minden mappa összecsukása (csak a fő kategóriák sora látszik)."""
        self.tree.collapseAll()

    def first_page_id(self) -> int | None:
        if self.store is None:
            return None
        for _depth, node in self.store.walk():
            if not node.is_folder:
                return node.id
        return None

    def _on_item_clicked(self, item, column=None) -> None:
        if item.data(0, KIND_ROLE) == "page":
            self.topic_chosen.emit(item.data(0, ID_ROLE))
        else:
            item.setExpanded(not item.isExpanded())

    # ------------------------------------------------------------------
    # Létrehozás / átnevezés / törlés
    # ------------------------------------------------------------------
    def _target_parent_id(self) -> int | None:
        """Új elem szülője: a kijelölt mappa, oldal esetén annak a szülője, különben a gyökér."""
        node_id = self.selected_id()
        if node_id is None:
            return None
        node = self.store.get_node(node_id)
        return node.id if node.is_folder else node.parent_id

    def _ask(self, title: str, label: str, text: str = "") -> str | None:
        value, ok = QInputDialog.getText(self, title, label, QLineEdit.EchoMode.Normal, text)
        return value.strip() if ok and value.strip() else None

    def create_page(self, title: str | None = None) -> int | None:
        if self.store is None:
            return None
        title = title or self._ask("Új oldal", "Az oldal címe:")
        if not title:
            return None
        try:
            node_id = self.store.add_page(self._target_parent_id(), title, f"<h1>{_esc(title)}</h1>")
        except StoreError as e:
            QMessageBox.warning(self, "Új oldal", str(e))
            return None
        log.info("Új oldal: #%s „%s”", node_id, title)
        self.reload(select_id=node_id)
        self.changed.emit()
        self.topic_chosen.emit(node_id)
        return node_id

    def create_folder(self, title: str | None = None) -> int | None:
        if self.store is None:
            return None
        title = title or self._ask("Új mappa", "A mappa neve:")
        if not title:
            return None
        try:
            node_id = self.store.add_folder(self._target_parent_id(), title)
        except StoreError as e:
            log.error("Új mappa létrehozása sikertelen: %s", e)
            QMessageBox.warning(self, "Új mappa", str(e))
            return None
        log.info("Új mappa: #%s „%s”", node_id, title)
        self.reload(select_id=node_id)
        self.changed.emit()
        return node_id

    def rename_selected(self, title: str | None = None) -> bool:
        node_id = self.selected_id()
        if node_id is None or self.store is None:
            return False
        old = self.store.get_node(node_id).title
        title = title or self._ask("Átnevezés", "Az új név:", old)
        if not title or title == old:
            return False
        try:
            self.store.rename(node_id, title)
            log.info("Átnevezve: #%s „%s” → „%s”", node_id, old, title)
        except StoreError as e:
            QMessageBox.warning(self, "Átnevezés", str(e))
            return False
        self.reload(select_id=node_id)
        self.changed.emit()
        return True

    def delete_selected(self, confirm: bool = True) -> bool:
        """Törlés a Kukába (visszaállítható)."""
        node_id = self.selected_id()
        if node_id is None or self.store is None:
            return False
        node = self.store.get_node(node_id)
        if confirm:
            what = "a mappát és a benne lévő összes oldalt" if node.is_folder else "az oldalt"
            r = QMessageBox.question(
                self, "Törlés", f"A Kukába teszed {what}: „{node.title}”?\nOnnan visszaállítható.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                return False
        if not self.delete_guard(node_id):
            return False
        self.store.delete(node_id)
        self.reload()
        self.changed.emit()
        self.message.emit(f"A Kukába került: {node.title}")
        return True

    # ------------------------------------------------------------------
    # Húzás
    # ------------------------------------------------------------------
    def _on_dropped(self, dragged_id: int, target_id, pos: int) -> None:
        store = self.store
        if store is None or target_id == dragged_id:
            return
        on_item, above, below, on_viewport = (
            QAbstractItemView.DropIndicatorPosition.OnItem, QAbstractItemView.DropIndicatorPosition.AboveItem,
            QAbstractItemView.DropIndicatorPosition.BelowItem, QAbstractItemView.DropIndicatorPosition.OnViewport)
        try:
            if target_id is None or pos == on_viewport:
                parent, index = None, None
            else:
                target = store.get_node(target_id)
                if pos == on_item and target.is_folder:
                    parent, index = target.id, None
                else:
                    parent = target.parent_id
                    siblings = [n.id for n in store.children(parent) if n.id != dragged_id]
                    if target_id not in siblings:
                        return
                    index = siblings.index(target_id) + (0 if pos == above else 1)
            store.move(dragged_id, parent, index)
            log.info("Áthelyezve: #%s → szülő: %s, hely: %s", dragged_id, parent, index)
        except StoreError as e:
            QMessageBox.warning(self, "Áthelyezés", str(e))
            return
        self.reload(select_id=dragged_id)
        self.changed.emit()

    # ------------------------------------------------------------------
    # Helyi menü, billentyűk
    # ------------------------------------------------------------------
    def _context_menu(self, point) -> None:
        if self.store is None:
            return
        item = self.tree.itemAt(point)
        if item is not None:
            self.tree.setCurrentItem(item)
        else:
            self.tree.setCurrentItem(None)
        menu = QMenu(self)
        menu.addAction("Új oldal", self.create_page)
        menu.addAction("Új mappa", self.create_folder)
        if item is not None:
            menu.addSeparator()
            menu.addAction("Átnevezés\tF2", self.rename_selected)
            menu.addAction("Törlés (Kuka)\tDel", self.delete_selected)
        menu.exec(self.tree.viewport().mapToGlobal(point))

    def eventFilter(self, obj, event):
        if obj is self.tree and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_F2:
                self.rename_selected()
                return True
            if event.key() == Qt.Key.Key_Delete:
                self.delete_selected()
                return True
        return super().eventFilter(obj, event)

    # ------------------------------------------------------------------
    # Keresés (FTS): csak a találatok és a szüleik látszanak
    # ------------------------------------------------------------------
    def set_filter(self, text: str) -> None:
        text = text.strip()
        items = list(self._iter_items())
        if self.store is None or not text:
            for item in items:
                item.setHidden(False)
            return
        visible: set[int] = set()
        for hit in self.store.search(text, limit=500):
            node_id = hit.node_id
            while node_id is not None and node_id not in visible:
                visible.add(node_id)
                node_id = self.store.get_node(node_id).parent_id
        for item in items:
            item.setHidden(item.data(0, ID_ROLE) not in visible)
        self.tree.expandAll()


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
