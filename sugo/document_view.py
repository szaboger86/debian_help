"""Jobb oldali panel: dokumentum megjelenítése és helyben szerkesztése (Qt-s HTML)."""
import shutil
from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QHBoxLayout, QLabel, QMessageBox, QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)

from .html_export import export_html, new_page_html
from .richtext_toolbar import RichTextToolbar

try:  # .odt olvasáshoz (pip install odfpy)
    from odf.opendocument import load as odf_load
    from odf.text import P as ODF_P
    ODF_OK = True
except ImportError:
    ODF_OK = False


class DocumentView(QWidget):
    """Megjelenítő + szerkesztő. Szerkesztés csak .html oldalakra engedélyezett.

    A szerkesztés helyben történik (WYSIWYG), formázó eszköztárral, a Szoftver-Tervező
    Naplójához hasonlóan: mentéskor a tartalom Qt-s HTML-ként íródik vissza, a régi
    állapotról .bak másolat készül.
    """

    state_changed = pyqtSignal()        # szerkesztési állapot / szerkeszthetőség változott
    message = pyqtSignal(str, int)      # állapotsor-üzenet (szöveg, ms; 0 = marad)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_path = None
        self.current_title = ""
        self.edit_mode = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.browser = QTextBrowser(self)
        self.browser.setProperty("editing", False)

        self.toolbar = RichTextToolbar(self.browser, self)
        self.toolbar.hide()

        self.edit_button = QPushButton("Szerkesztés", self)
        self.edit_button.clicked.connect(self.start_editing)
        self.save_button = QPushButton("Mentés", self)
        self.save_button.clicked.connect(self.save_current)
        self.done_button = QPushButton("Kész", self)
        self.done_button.setToolTip("Mentés és kilépés a szerkesztésből")
        self.done_button.clicked.connect(self.finish_editing)
        self.cancel_button = QPushButton("Mégse", self)
        self.cancel_button.setToolTip("Módosítások elvetése")
        self.cancel_button.clicked.connect(self.cancel_editing)
        self.status_label = QLabel("", self)
        buttons = QHBoxLayout()
        buttons.addWidget(self.status_label)
        buttons.addStretch(1)
        for b in (self.edit_button, self.save_button, self.done_button, self.cancel_button):
            buttons.addWidget(b)
        self.browser.document().modificationChanged.connect(self._on_modification_changed)

        layout.addWidget(self.toolbar)
        layout.addWidget(self.browser, 1)
        layout.addLayout(buttons)
        self._update_ui()

    # ------------------------------------------------------------------
    # Állapot
    # ------------------------------------------------------------------
    def exists(self):
        return self.current_path is not None and self.current_path.exists()

    def is_editable(self):
        return self.exists() and self.current_path.suffix == ".html"

    def can_create(self):
        return (self.current_path is not None and not self.current_path.exists()
                and self.current_path.suffix == ".html")

    def is_modified(self):
        return self.edit_mode and self.browser.document().isModified()

    def _update_ui(self):
        creatable = self.can_create()
        self.edit_button.setText("Létrehozás" if creatable else "Szerkesztés")
        self.edit_button.setVisible(not self.edit_mode)
        self.edit_button.setEnabled(self.is_editable() or creatable)
        self.edit_button.setToolTip(
            "" if (self.is_editable() or creatable)
            else "Csak .html oldal szerkeszthető")
        for b in (self.save_button, self.done_button, self.cancel_button):
            b.setVisible(self.edit_mode)
        self.toolbar.setVisible(self.edit_mode)
        if not self.edit_mode:
            self.status_label.setText("")
        self.state_changed.emit()

    def _on_modification_changed(self, modified):
        if self.edit_mode and modified:
            self.status_label.setText("● Módosítva (nincs mentve)")

    # ------------------------------------------------------------------
    # Betöltés
    # ------------------------------------------------------------------
    def load_file(self, path: Path, title: str = ""):
        """Fájl megjelenítése. Hiányzó .md esetén létrehozási lehetőséget kínál."""
        self.current_path = path
        self.current_title = title or path.stem
        doc = self.browser
        doc.setSearchPaths([str(path.parent)])   # relatív képekhez
        try:
            if not path.exists():
                note = ("Ez az oldal még nem létezik. A <b>Létrehozás</b> gombbal elkészítheted."
                        if path.suffix == ".html" else "A fájl nem található.")
                doc.setHtml(f"<h1>{self.current_title}</h1><p>{note}</p>")
            elif path.suffix == ".html":
                doc.setHtml(path.read_text(encoding="utf-8"))
            elif path.suffix == ".md":        # régi Markdown: csak olvasható
                doc.setMarkdown(path.read_text(encoding="utf-8"))
            elif path.suffix == ".odt":
                if ODF_OK:
                    d = odf_load(path.as_posix())
                    doc.setPlainText("".join(p.text_content() + "\n\n"
                                             for p in d.getElementsByType(ODF_P)))
                else:
                    doc.setPlainText("Az 'odfpy' könyvtár hiányzik.")
            else:
                doc.setPlainText("A fájl formátuma nem támogatott.")
        except Exception as e:  # olvasási / kódolási hiba
            QMessageBox.critical(self, "Hiba", f"A fájl olvasási hibája: {e}")
            doc.setPlainText("Hiba a fájl olvasásakor.")
        doc.document().setModified(False)
        self._update_ui()

    # ------------------------------------------------------------------
    # Szerkesztés
    # ------------------------------------------------------------------
    def set_edit_mode(self, enabled: bool):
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

    def start_editing(self):
        if self.edit_mode:
            return
        if self.can_create():
            try:
                self.current_path.parent.mkdir(parents=True, exist_ok=True)
                self.current_path.write_text(new_page_html(self.current_title), encoding="utf-8")
            except OSError as e:
                QMessageBox.critical(self, "Hiba", f"Az oldal nem hozható létre: {e}")
                return
            self.load_file(self.current_path, self.current_title)
        if not self.is_editable():
            return
        self.set_edit_mode(True)
        self.message.emit(f"Szerkesztés: {self.current_path.name}", 0)

    def cancel_editing(self):
        if not self.edit_mode:
            return
        if self.is_modified():
            r = QMessageBox.question(
                self, "Szerkesztés elvetése",
                "A módosítások elvesznek. Biztosan elveted őket?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        self.set_edit_mode(False)
        self.load_file(self.current_path, self.current_title)
        self.message.emit("", 1)

    def save_current(self):
        """Mentés Qt-s HTML-ként. True, ha sikerült (vagy nincs mit menteni)."""
        if not self.edit_mode:
            return True
        path = self.current_path
        doc = self.browser.document()
        try:
            text = export_html(doc)
            shutil.copy2(path, path.with_name(path.name + ".bak"))  # egy szintű biztonsági mentés
            path.write_text(text, encoding="utf-8")
        except Exception as e:
            QMessageBox.critical(self, "Hiba", f"Hiba a fájl mentésekor: {e}")
            return False
        doc.setModified(False)
        stamp = datetime.now().strftime("%H:%M:%S")
        self.status_label.setText(f"✔ Mentve ({stamp})")
        self.message.emit(f"Mentve: {path.name}", 6000)
        return True

    def finish_editing(self):
        """Mentés és kilépés a szerkesztésből; a nézet a mentett fájlból töltődik újra."""
        if not self.edit_mode:
            return
        if self.is_modified() and not self.save_current():
            return
        self.set_edit_mode(False)
        self.load_file(self.current_path, self.current_title)
        self.message.emit(f"Mentve: {self.current_path.name}", 6000)

    def confirm_leave_edit(self):
        """Elhagyható-e a jelenlegi szerkesztés? (Mentés / Elvetés / Mégse)"""
        if not self.is_modified():
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Mentetlen módosítások")
        box.setText(f"A(z) {self.current_path.name} módosult. Mented a változásokat?")
        save = box.addButton("Mentés", QMessageBox.AcceptRole)
        discard = box.addButton("Elvetés", QMessageBox.DestructiveRole)
        box.addButton("Mégse", QMessageBox.RejectRole)
        box.setDefaultButton(save)
        box.exec_()
        clicked = box.clickedButton()
        if clicked is save:
            return self.save_current()
        return clicked is discard
