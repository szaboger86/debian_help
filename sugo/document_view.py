"""Jobb oldali panel: az adatbázisban lévő oldal megjelenítése és helyben szerkesztése."""
from __future__ import annotations

import logging
import mimetypes
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QImage, QTextImageFormat
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)

from .html_export import export_html
from .richtext_toolbar import RichTextToolbar
from .store import Store, StoreError, asset_url, parse_asset_url
from .text_sizes import normalize_font_sizes

log = logging.getLogger(__name__)

MAX_IMAGE_WIDTH = 700       # ennél szélesebb képet beszúráskor ide kicsinyítünk


class StoreBrowser(QTextBrowser):
    """QTextBrowser, ami a sugo-asset:<id> képeket az adatbázisból tölti be."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.store: Store | None = None

    def loadResource(self, rtype, url):
        asset_id = parse_asset_url(url.toString())
        if asset_id is not None and self.store is not None:
            try:
                image = QImage.fromData(self.store.get_asset(asset_id).data)
            except StoreError:
                image = QImage()
            if not image.isNull():
                return image
        return super().loadResource(rtype, url)


class DocumentView(QWidget):
    """Megjelenítő + szerkesztő egy adatbázis-oldalhoz.

    A szerkesztés helyben történik (WYSIWYG), formázó eszköztárral, a Szoftver-Tervező
    Naplójához hasonlóan. Mentéskor az oldal Qt-s HTML-je az adatbázisba kerül, az előző
    állapotok az előzményekben maradnak (oldalanként az utolsó 10).
    """

    state_changed = Signal()        # szerkesztési állapot / szerkeszthetőség változott
    message = Signal(str, int)      # állapotsor-üzenet (szöveg, ms; 0 = marad)
    saved = Signal(int)             # oldal mentve (node_id)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.store: Store | None = None
        self.node_id: int | None = None
        self.title = ""
        self.edit_mode = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.browser = StoreBrowser(self)
        self.browser.setProperty("editing", False)

        self.toolbar = RichTextToolbar(self.browser, self)
        self.toolbar.image_requested.connect(self.insert_image)
        self.toolbar.hide()

        # A gombsor csak szerkesztés közben látszik; a szerkesztés indítása az Oldal menüben
        # (Szerkesztés, Ctrl+E) van, mert ritkán kell.
        self.save_button = QPushButton("Mentés", self)
        self.save_button.setToolTip(
            "Az oldal módosításainak mentése az adatbázisba (Ctrl+S).\n"
            "Az előző állapot a Korábbi állapotok között megmarad, a szerkesztésben maradsz.")
        self.save_button.clicked.connect(self.save_current)
        self.done_button = QPushButton("Kész", self)
        self.done_button.setToolTip("Mentés és kilépés a szerkesztésből (Ctrl+Enter)")
        self.done_button.clicked.connect(self.finish_editing)
        self.cancel_button = QPushButton("Mégse", self)
        self.cancel_button.setToolTip("A mentetlen módosítások elvetése és kilépés a szerkesztésből")
        self.cancel_button.clicked.connect(self.cancel_editing)
        self.status_label = QLabel("", self)
        self.status_label.setToolTip("Az oldal mentési állapota")
        self.edit_bar = QWidget(self)
        buttons = QHBoxLayout(self.edit_bar)
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.addWidget(self.status_label)
        buttons.addStretch(1)
        for b in (self.save_button, self.done_button, self.cancel_button):
            buttons.addWidget(b)
        self.browser.document().modificationChanged.connect(self._on_modification_changed)

        layout.addWidget(self.toolbar)
        layout.addWidget(self.browser, 1)
        layout.addWidget(self.edit_bar)
        self.clear()

    # ------------------------------------------------------------------
    # Adatbázis, állapot
    # ------------------------------------------------------------------
    def set_store(self, store: Store | None) -> None:
        self.store = store
        self.browser.store = store
        self.node_id = None
        self.set_edit_mode(False)
        self.clear()

    def clear(self, hint: str | None = None) -> None:
        """Nincs megnyitott oldal."""
        self.node_id = None
        self.title = ""
        text = hint or ("Válassz egy oldalt a bal oldali fából. Új oldal: Ctrl+N. "
                        "Szerkesztés: Oldal menü → Szerkesztés (Ctrl+E).")
        self.browser.setHtml(f"<p><i>{text}</i></p>")
        self.browser.document().setModified(False)
        self._update_ui()

    def is_editable(self) -> bool:
        if self.store is None or self.node_id is None:
            return False
        try:
            node = self.store.get_node(self.node_id)
        except StoreError:
            return False
        return node.kind == "page" and node.deleted_at is None

    def is_modified(self) -> bool:
        return self.edit_mode and self.browser.document().isModified()

    def _update_ui(self) -> None:
        self.edit_bar.setVisible(self.edit_mode)
        self.toolbar.setVisible(self.edit_mode)
        if not self.edit_mode:
            self.status_label.setText("")
        self.state_changed.emit()

    def _on_modification_changed(self, modified: bool) -> None:
        if self.edit_mode and modified:
            self.status_label.setText("● Módosítva (nincs mentve)")

    # ------------------------------------------------------------------
    # Betöltés
    # ------------------------------------------------------------------
    def load_node(self, node_id: int) -> None:
        """Egy oldal megjelenítése az adatbázisból."""
        try:
            node = self.store.get_node(node_id)
            html = self.store.page_html(node_id) if node.kind == "page" else ""
        except StoreError as e:
            self.clear(str(e))
            return
        self.node_id = node_id
        self.title = node.title
        self.browser.setHtml(html)
        self.browser.document().setModified(False)
        self._update_ui()

    def reload(self) -> None:
        """A jelenlegi oldal újratöltése (pl. előzmény visszaállítása után)."""
        if self.node_id is not None:
            self.set_edit_mode(False)
            self.load_node(self.node_id)

    def refresh_after_structure_change(self) -> None:
        """Fa-művelet után: ha az oldal törlődött, kiürül a nézet; átnevezés esetén a cím frissül."""
        if self.node_id is None or self.store is None:
            return
        try:
            node = self.store.get_node(self.node_id)
        except StoreError:
            node = None
        if node is None or node.deleted_at is not None:
            self.set_edit_mode(False)
            self.clear()
        else:
            self.title = node.title

    # ------------------------------------------------------------------
    # Szerkesztés
    # ------------------------------------------------------------------
    def set_edit_mode(self, enabled: bool) -> None:
        self.edit_mode = enabled
        b = self.browser
        b.setReadOnly(not enabled)
        b.setOpenLinks(not enabled)
        b.setProperty("editing", enabled)
        b.style().unpolish(b)
        b.style().polish(b)
        if enabled:
            b.setFocus()
        self._update_ui()

    def start_editing(self) -> None:
        if self.edit_mode or not self.is_editable():
            return
        # A relatív/pixeles betűméreteket (címsor-címkék, `xx-large`, `16px`) tényleges pontméretre váltjuk,
        # hogy minden szöveg - a címsorok is - állítható legyen. A kinézet nem változik, és nem számít
        # módosításnak (nincs "mentetlen" jelzés, nincs visszavonható lépés).
        doc = self.browser.document()
        changed = normalize_font_sizes(doc)
        doc.setModified(False)
        doc.clearUndoRedoStacks()
        self.set_edit_mode(True)
        log.debug("Szerkesztés indul: #%s „%s” (%d betűméret rendezve)", self.node_id, self.title, changed)
        self.message.emit(f"Szerkesztés: {self.title}", 0)

    def cancel_editing(self) -> None:
        if not self.edit_mode:
            return
        if self.is_modified():
            r = QMessageBox.question(
                self, "Szerkesztés elvetése",
                "A módosítások elvesznek. Biztosan elveted őket?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                return
        self.set_edit_mode(False)
        self.load_node(self.node_id)
        self.message.emit("", 1)

    def save_current(self) -> bool:
        """Mentés az adatbázisba. True, ha sikerült (vagy nincs mit menteni)."""
        if not self.edit_mode:
            return True
        doc = self.browser.document()
        try:
            self.store.save_page(self.node_id, export_html(doc))
        except StoreError as e:
            log.error("Oldal mentése sikertelen (#%s): %s", self.node_id, e)
            QMessageBox.critical(self, "Hiba", f"Hiba a mentéskor: {e}")
            return False
        doc.setModified(False)
        log.info("Oldal mentve: #%s „%s”", self.node_id, self.title)
        self.status_label.setText(f"✔ Mentve ({datetime.now().strftime('%H:%M:%S')})")
        self.message.emit(f"Mentve: {self.title}", 6000)
        self.saved.emit(self.node_id)
        return True

    def finish_editing(self) -> None:
        """Mentés és kilépés a szerkesztésből; a nézet a mentett oldalból töltődik újra."""
        if not self.edit_mode:
            return
        if self.is_modified() and not self.save_current():
            return
        self.set_edit_mode(False)
        self.load_node(self.node_id)
        self.message.emit(f"Mentve: {self.title}", 6000)

    def confirm_leave_edit(self) -> bool:
        """Elhagyható-e a jelenlegi szerkesztés? (Mentés / Elvetés / Mégse)"""
        if not self.is_modified():
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Mentetlen módosítások")
        box.setText(f"A(z) „{self.title}” oldal módosult. Mented a változásokat?")
        save = box.addButton("Mentés", QMessageBox.ButtonRole.AcceptRole)
        discard = box.addButton("Elvetés", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Mégse", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save:
            return self.save_current()
        return clicked is discard

    # ------------------------------------------------------------------
    # Képek
    # ------------------------------------------------------------------
    def insert_image(self, path=None) -> bool:
        """Kép beszúrása a kurzor helyére (az adatbázisba kerül). path nélkül fájlválasztó nyílik."""
        if not self.edit_mode:
            return False
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                self, "Kép beszúrása", str(Path.home()),
                "Képek (*.png *.jpg *.jpeg *.gif *.bmp *.svg *.webp);;Minden fájl (*)")
        if not path:
            return False
        path = Path(path)
        try:
            data = path.read_bytes()
        except OSError as e:
            log.error("Kép beszúrása sikertelen (%s): %s", path, e)
            QMessageBox.warning(self, "Kép beszúrása", f"A fájl nem olvasható: {e}")
            return False
        image = QImage.fromData(data)
        if image.isNull():
            log.warning("Kép beszúrása: nem érvényes kép: %s", path)
            QMessageBox.warning(self, "Kép beszúrása", "A fájl nem érvényes kép.")
            return False
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        asset_id = self.store.add_asset(path.name, mime, data)
        fmt = QTextImageFormat()
        fmt.setName(asset_url(asset_id))
        if image.width() > MAX_IMAGE_WIDTH:
            fmt.setWidth(MAX_IMAGE_WIDTH)
            fmt.setHeight(round(image.height() * MAX_IMAGE_WIDTH / image.width()))
        self.browser.textCursor().insertImage(fmt)
        log.info("Kép beszúrva: %s (%dx%d)", path.name, image.width(), image.height())
        self.browser.setFocus()
        return True
