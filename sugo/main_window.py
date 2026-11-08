"""Főablak: menüsor, a témafa és a dokumentumnézet összekötése, adatbázis-kezelés."""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QMainWindow, QMenu, QMessageBox, QToolBar, QVBoxLayout,
    QWidget,
)

from .about import about_html
from .build_info import build_info
from .config import APP_NAME
from .dialogs import HistoryDialog, TrashDialog
from .document_view import DocumentView
from .exporter import export_html_folder
from .icons import apply_action_icons
from .info_dialogs import DbInfoDialog, LogDialog
from .html_export import markdown_to_html
from .importer import import_folder, load_page_html
from .sample_help import populate_sample
from .ribbon import RibbonBar
from .settings_dialog import SettingsDialog
from .store import Store, StoreError
from .theme import apply_theme, effective_dark
from .topic_tree import TopicTree
from .user_settings import add_recent, clear_recent, recent_databases

log = logging.getLogger(__name__)

DB_FILTER = "Súgó-adatbázis (*.db);;Minden fájl (*)"


class MainWindow(QMainWindow):
    toolbar_mode_changed = Signal(str)

    def __init__(self, store: Store):
        """store: a program saját munka-adatbázisa. A .db fájlok betöltése ebbe másolja a tartalmat,
        a mentés kiírja belőle; a fájlok maguk sosem élő adatbázisok."""
        super().__init__()
        self.store: Store = store
        self.setMinimumSize(1280, 900)

        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.ribbon = RibbonBar(self)                 # szalag mód: a menüsor helyett (alapból rejtve)
        self.ribbon.hide()
        outer.addWidget(self.ribbon)
        content = QWidget(central)
        layout = QHBoxLayout(content)
        outer.addWidget(content, 1)
        self.topics = TopicTree(self)
        self.view = DocumentView(self)
        layout.addWidget(self.topics, 1)
        layout.addWidget(self.view, 3)

        self._create_menus()
        self._create_toolbars()

        self.topics.topic_chosen.connect(self.open_topic)
        self.topics.changed.connect(self._on_tree_changed)
        self.topics.message.connect(lambda text: self.statusBar().showMessage(text, 6000))
        self.topics.delete_guard = self._guard_delete
        self.view.state_changed.connect(self._update_actions)
        self.view.saved.connect(lambda _id: self._update_title())
        self.view.message.connect(lambda text, ms: self.statusBar().showMessage(text, ms))

        self._show_content()
        self._rebuild_recent_menu()

    # ------------------------------------------------------------------
    # A munka-adatbázis megjelenítése / lezárása
    # ------------------------------------------------------------------
    def _show_content(self, message: str | None = None) -> None:
        """A fa és a nézet újraépítése a munka-adatbázis jelenlegi tartalmából."""
        store = self.store
        self.topics.set_store(store)
        self.view.set_store(store)
        first = self.topics.first_page_id()
        pages = sum(1 for _d, n in store.walk() if not n.is_folder)
        if first is not None:
            self.topics.select_node(first)
            self.view.load_node(first)
        else:
            self.view.clear("A program tartalma üres, nincs benne egyetlen oldal sem. "
                            "Új oldal: Ctrl+N (vagy jobb klikk a bal oldali fában → Új oldal).")
        self._update_title()
        self._update_actions()
        base = message or "Tartalom"
        self.statusBar().showMessage(
            f"{base} – " + (f"{pages} oldal" if pages else "üres, nincs benne oldal"), 8000)

    def _update_title(self) -> None:
        file, unsynced = self.store.sync_state()
        label = Path(file).name if file else "nincs fájlhoz kötve"
        suffix = " – nem mentett változásokkal" if unsynced else ""
        channel = " (Előzetes)" if build_info()["channel"] == "preview" else ""
        self.setWindowTitle(f"{APP_NAME}{channel} – {label}{suffix}")

    @staticmethod
    def _close_store(store: Store) -> None:
        try:
            store.remove_unused_assets()        # beszúrt, de el nem mentett képek takarítása
        finally:
            store.close()

    def closeEvent(self, event):
        if not self.view.confirm_leave_edit():
            event.ignore()
            return
        if self.store is not None:
            self._close_store(self.store)        # a munka-adatbázis megmarad a következő indításra
            self.store = None
        event.accept()

    # ------------------------------------------------------------------
    # Témafa <-> nézet
    # ------------------------------------------------------------------
    def open_topic(self, node_id: int) -> None:
        if node_id == self.view.node_id and not self.view.edit_mode:
            return
        if not self.view.confirm_leave_edit():
            self.topics.select_node(self.view.node_id)       # maradunk a szerkesztett oldalon
            return
        self.view.set_edit_mode(False)
        self.view.load_node(node_id)
        log.debug("Oldal megnyitva: #%s „%s”", node_id, self.view.title)

    def _guard_delete(self, node_id: int) -> bool:
        """Törlés előtt: ha a törlendő elem (vagy az egyik szülője) a szerkesztett oldal, rákérdez."""
        current = self.view.node_id
        chain = set()
        while current is not None and self.store is not None:
            chain.add(current)
            current = self.store.get_node(current).parent_id
        if node_id in chain and self.view.edit_mode:
            if not self.view.confirm_leave_edit():
                return False
            self.view.set_edit_mode(False)
        return True

    def _on_tree_changed(self) -> None:
        self.view.refresh_after_structure_change()
        self._update_title()
        self._update_actions()

    # ------------------------------------------------------------------
    # Adatbázis-műveletek
    # ------------------------------------------------------------------
    def _warn(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)

    def _start_dir(self) -> str:
        """A fájlválasztók kezdő mappája: a legutóbb betöltött/mentett fájl helye, különben az otthoni."""
        file, _unsynced = self.store.sync_state()
        if file and Path(file).parent.is_dir():
            return str(Path(file).parent)
        return str(Path.home())

    def _choose(self, title: str, text: str, info: str, buttons: list[tuple[str, str]],
                icon=QMessageBox.Icon.Warning) -> str | None:
        """Többgombos kérdés. buttons: (felirat, kulcs) párok, az utolsó a Mégse. A kiválasztott
        kulcsot adja vissza (None, ha az ablakot bezárták)."""
        box = QMessageBox(self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(text)
        box.setInformativeText(info)
        made = []
        for label, key in buttons:
            role = QMessageBox.ButtonRole.RejectRole if key == "cancel" else QMessageBox.ButtonRole.AcceptRole
            made.append((box.addButton(label, role), key))
        box.setDefaultButton(made[-1][0])
        box.exec()
        clicked = box.clickedButton()
        return next((key for btn, key in made if btn is clicked), None)

    def _confirm_replace(self, title: str, action: str, what: str, always: bool = False) -> bool:
        """A program tartalmát felülíró/törlő művelet előtti megerősítés.
        Ha a tartalom nincs elmentve .db fájlba, figyelmeztet, és felajánlja az előzetes mentést.
        always=True: akkor is megkérdezi, ha minden el van mentve (pl. kiürítés)."""
        _file, unsynced = self.store.sync_state()
        if not unsynced and not always:
            return True
        buttons = [(action, "go")]
        if unsynced:
            text = f"A program jelenlegi tartalma még nincs elmentve .db fájlba, és {what}"
            info = ("A művelet után ez a tartalom elvész. Ha meg akarod őrizni, előbb mentsd az "
                    "Adatbázis mentése… menüvel.")
            buttons.append(("Előbb mentés…", "save"))
        else:
            text = f"Biztosan folytatod? {what[0].upper() + what[1:]}"
            info = "A korábban elmentett .db fájlokhoz nem nyúl."
        buttons.append(("Mégse", "cancel"))
        choice = self._choose(title, text, info, buttons)
        if choice == "save":
            return self.save_database_as()
        return choice == "go"

    def _after_content_replaced(self, message: str) -> None:
        self.view.set_edit_mode(False)
        self._show_content(message)
        self._rebuild_recent_menu()

    def open_database(self, path=None) -> bool:
        """Adatbázis betöltése: a .db fájl tartalma BEMÁSOLÓDIK a programba (a fájlhoz nem nyúl;
        a program korábbi tartalma felülíródik)."""
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, "Adatbázis betöltése", self._start_dir(), DB_FILTER)
            if not path:
                return False
        path = Path(path)
        try:
            Store.probe_version(path)                       # előbb ellenőrzés, még semmit nem módosítva
        except StoreError as e:
            log.error("Adatbázis betöltése sikertelen (%s): %s", path, e)
            QMessageBox.critical(self, "Adatbázis betöltése", str(e))
            return False
        if not self.view.confirm_leave_edit():
            return False
        if not self._confirm_replace("Adatbázis betöltése", "Betöltés (felülírás)",
                                     f"a betöltés felülírja a(z) {path.name} tartalmával."):
            log.info("Adatbázis betöltése megszakítva a felhasználó által: %s", path)
            return False
        self.view.set_edit_mode(False)
        try:
            self.store.replace_with(path)
            self.store.mark_synced(path)
        except (StoreError, OSError, sqlite3.Error) as e:
            log.error("Adatbázis betöltése sikertelen (%s): %s", path, e)
            QMessageBox.critical(self, "Adatbázis betöltése", str(e))
            return False
        add_recent(path)
        log.info("Adatbázis betöltve a programba: %s (%d oldal)", path,
                 sum(1 for _d, n in self.store.walk() if not n.is_folder))
        self._after_content_replaced(f"Betöltve: {path.name}")
        return True

    def new_database(self, with_sample: bool | None = None) -> bool:
        """Új, kezdőállapotú tartalom a programban (példa-súgóval vagy üresen). Fájlhoz nem nyúl."""
        if not self.view.confirm_leave_edit():
            return False
        if not self._confirm_replace("Új adatbázis", "Új adatbázis (felülírás)",
                                     "az új adatbázis lecseréli a program teljes tartalmát."):
            return False
        if with_sample is None:
            choice = self._choose(
                "Új adatbázis", "Mivel induljon az új adatbázis?",
                "A program mostani tartalma lecserélődik. A mentett .db fájlokhoz nem nyúl.",
                [("Példa-súgóval", "sample"), ("Üresen", "empty"), ("Mégse", "cancel")],
                icon=QMessageBox.Icon.Question)
            if choice not in ("sample", "empty"):
                return False
            with_sample = choice == "sample"
        self.view.set_edit_mode(False)
        try:
            with self.store.transaction():
                self.store.clear_all_rows()
                if with_sample:
                    populate_sample(self.store)
            self.store.vacuum()
            self.store.mark_synced(None)
        except (StoreError, OSError) as e:
            log.error("Új adatbázis létrehozása sikertelen: %s", e)
            QMessageBox.critical(self, "Új adatbázis", str(e))
            return False
        log.info("Új adatbázis a programban (%s)", "példa-súgóval" if with_sample else "üresen")
        self._after_content_replaced("Új adatbázis")
        return True

    def _ensure_saved_for_copy(self) -> bool:
        """Másolat/exportálás előtt: a mentetlen szerkesztés bekerüljön-e? (Mentés / Elvetés / Mégse)"""
        return self.view.confirm_leave_edit()

    def _confirm_overwrite(self, path: Path) -> bool:
        """Létező fájl felülírásának megerősítése (alapból a Nem az alapértelmezett)."""
        kind = ("súgó-adatbázis" if Store.is_store_file(path) else
                "NEM súgó-adatbázis (más tartalmú fájl)")
        answer = QMessageBox.question(
            self, "Fájl felülírása",
            f"A(z) {path.name} nevű fájl már létezik ({kind}).\n"
            f"Felülírod? A fájl mostani tartalma végleg elvész.\n\n{path.parent}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def save_database_as(self, path=None, overwrite: bool | None = None) -> bool:
        """Adatbázis mentése: a program teljes tartalma egy .db fájlba kerül. Létező fájlt megerősítés
        után felülír (overwrite=True: megerősítés nélkül, tesztekhez)."""
        if not self._ensure_saved_for_copy():
            return False
        if path is None:
            file, _unsynced = self.store.sync_state()
            suggestion = Path(file).name if file else "sugo.db"
            path, _ = QFileDialog.getSaveFileName(
                self, "Adatbázis mentése", str(Path(self._start_dir()) / suggestion), DB_FILTER,
                options=QFileDialog.Option.DontConfirmOverwrite)          # a megerősítést mi kérjük
            if not path:
                return False
        path = Path(path)
        if path.suffix.lower() != ".db":
            path = path.with_name(path.name + ".db")
        if path.exists():
            if path.resolve() == self.store.path.resolve():
                self._warn("Adatbázis mentése",
                           "Ez a program saját munka-adatbázisa, erre nem menthető.\n"
                           "Válassz másik fájlnevet.")
                return False
            if overwrite is None and not self._confirm_overwrite(path):
                return False
            overwrite = True
        try:
            self.store.backup_to(path, overwrite=bool(overwrite))
            self.store.mark_synced(path)
        except (StoreError, OSError) as e:
            log.error("Adatbázis mentése sikertelen (%s): %s", path, e)
            QMessageBox.critical(self, "Adatbázis mentése", str(e))
            return False
        add_recent(path)
        log.info("Adatbázis elmentve a felhasználó által: %s", path)
        self._rebuild_recent_menu()
        self._update_title()
        self.statusBar().showMessage(f"Adatbázis elmentve: {path}", 8000)
        return True

    def import_folder(self, folder=None) -> bool:
        if folder is None:
            folder = QFileDialog.getExistingDirectory(self, "Importálás mappából", str(Path.home()))
            if not folder:
                return False
        try:
            result = import_folder(self.store, folder, md_to_html=markdown_to_html)
        except (StoreError, OSError) as e:
            log.error("Importálás sikertelen (%s): %s", folder, e)
            QMessageBox.critical(self, "Importálás", f"Az importálás nem sikerült, semmi nem került be:\n{e}")
            return False
        log.info("Importálás kész: %s – %d oldal, %d mappa, %d kép, %d kihagyva, %d hiányzó kép",
                 folder, result.pages, result.folders, result.assets, len(result.skipped), len(result.missing_assets))
        self.topics.reload()
        self._on_tree_changed()
        lines = [f"{result.pages} oldal és {result.folders} mappa került be, {result.assets} képpel."]
        if result.skipped:
            lines.append(f"Kihagyva ({len(result.skipped)}): " + "; ".join(result.skipped[:5]))
        if result.missing_assets:
            lines.append(f"Hiányzó képek: {len(result.missing_assets)} db.")
        QMessageBox.information(self, "Importálás", "\n".join(lines))
        return True

    def export_folder(self, folder=None) -> bool:
        if not self._ensure_saved_for_copy():
            return False
        if folder is None:
            folder = QFileDialog.getExistingDirectory(self, "Exportálás HTML-mappába (üres mappa kell)", str(Path.home()))
            if not folder:
                return False
        try:
            count = export_html_folder(self.store, folder)
        except (StoreError, OSError) as e:
            log.error("Exportálás sikertelen (%s): %s", folder, e)
            QMessageBox.critical(self, "Exportálás", str(e))
            return False
        self.statusBar().showMessage(f"{count} oldal exportálva: {folder}", 8000)
        return True

    def replace_page_from_file(self, path=None) -> bool:
        """A megnyitott oldal tartalmát egy HTML fájléra cseréli (új mentésként: a régi állapot
        a Korábbi állapotok között megmarad)."""
        if self.view.node_id is None or self.view.edit_mode or not self.view.is_editable():
            return False
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                self, "Oldal tartalmának cseréje fájlból", str(Path.home()),
                "HTML fájlok (*.html *.htm);;Minden fájl (*)")
            if not path:
                return False
        path = Path(path)
        answer = QMessageBox.question(
            self, "Tartalom cseréje",
            f"A(z) „{self.view.title}” oldal tartalmát lecseréled a(z) {path.name} fájléra?\n"
            "A jelenlegi állapot megmarad a Korábbi állapotok között.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return False
        try:
            html, _result = load_page_html(self.store, path)
            if html is None:
                raise StoreError("A fájl nem importálható.")
            self.store.save_page(self.view.node_id, html)
        except (StoreError, OSError, UnicodeDecodeError) as e:
            log.error("Tartalom cseréje sikertelen (%s): %s", path, e)
            QMessageBox.critical(self, "Tartalom cseréje", str(e))
            return False
        log.info("Oldal tartalma lecserélve: „%s” ← %s", self.view.title, path)
        self.view.reload()
        self.statusBar().showMessage(f"Az oldal tartalma lecserélve: {path.name}", 8000)
        return True

    def clear_database(self, confirm: bool = True) -> bool:
        """Teszteléshez: a program tartalmának végleges törlése, üres tartalommal folytatás.
        A korábban betöltött/mentett .db fájlokhoz nem nyúl."""
        if confirm and not self._confirm_replace(
                "Adatbázis ürítése", "Ürítés",
                "az ürítés a program teljes tartalmát végleg törli.", always=True):
            return False
        self.view.set_edit_mode(False)                 # a szerkesztett oldal is megszűnik: nincs mit menteni
        try:
            self.store.clear_all()
            self.store.mark_synced(None)
        except (StoreError, OSError) as e:
            log.error("Adatbázis ürítése sikertelen: %s", e)
            QMessageBox.critical(self, "Adatbázis ürítése", str(e))
            return False
        log.warning("A program tartalma kiürítve a felhasználó kérésére")
        self._after_content_replaced("Kiürítve")
        return True

    # ------------------------------------------------------------------
    # Kuka, előzmények
    # ------------------------------------------------------------------
    def show_trash(self) -> None:
        log.debug("Kuka megnyitva")
        dialog = TrashDialog(self.store, self)
        dialog.changed.connect(lambda: (self.topics.reload(), self._on_tree_changed()))
        dialog.exec()

    def show_history(self) -> None:
        if self.view.node_id is None or self.view.edit_mode:
            return
        dialog = HistoryDialog(self.store, self.view.node_id, self)
        dialog.exec()
        if dialog.restored:
            self.view.reload()
            self.statusBar().showMessage("Az oldal korábbi állapota visszaállítva.", 6000)

    # ------------------------------------------------------------------
    # Menüsor
    # ------------------------------------------------------------------
    def _action(self, text, slot, shortcut=None, tip=None) -> QAction:
        """Menüpont tooltip-pel és állapotsori magyarázattal (a menüben egérrel fölé víve látszik)."""
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(shortcut)
        if tip:
            action.setToolTip(tip)
            action.setStatusTip(tip)
        action.triggered.connect(lambda _checked=False: slot())
        return action

    def _create_menus(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&Fájl")
        self.action_new_db = self._action(
            "Új &adatbázis…", self.new_database,
            tip="A program tartalmának lecserélése új, példa-súgós vagy üres adatbázisra. "
                "A mentett .db fájlokhoz nem nyúl.")
        self.action_open_db = self._action(
            "Adatbázis &betöltése…", self.open_database, QKeySequence.StandardKey.Open,
            "Egy .db fájl tartalmának betöltése a programba. A fájlhoz nem nyúl, a program mostani "
            "tartalma felülíródik (ha nincs elmentve, előbb figyelmeztet).")
        self.recent_menu = QMenu("&Legutóbbi adatbázisok", self)
        self.recent_menu.setToolTip("A legutóbb betöltött vagy mentett .db fájlok gyors betöltése.")
        self.recent_menu.setToolTipsVisible(True)
        self.action_save_as = self._action(
            "Adatbázis &mentése…", self.save_database_as, "Ctrl+Shift+S",
            "A program teljes tartalmának (oldalak, mappák, képek, előzmények) mentése egy .db fájlba. "
            "Létező fájlt megerősítés után felülír.")
        self.action_import = self._action(
            "&Importálás mappából…", self.import_folder,
            tip="HTML és Markdown fájlok betöltése egy mappából új oldalakként, a képeikkel együtt.")
        self.action_export = self._action(
            "&Exportálás HTML-mappába…", self.export_folder,
            tip="Az oldalak mentése különálló HTML fájlokként egy üres mappába (a fa mappaszerkezetével).")
        self.action_clear_db = self._action(
            "Adatbázis ürítése… (teszteléshez)", self.clear_database,
            tip="Teszteléshez: a program tartalmát (oldalak, mappák, képek, előzmények, Kuka) végleg törli, "
                "üres lappal indulsz tovább. A mentett .db fájlokhoz nem nyúl.")
        self.action_settings = self._action(
            "&Beállítások…", self.show_settings, "Ctrl+,",
            "A program beállításai (megjelenés, téma).")
        self.action_quit = self._action("&Kilépés", self.close, QKeySequence.StandardKey.Quit,
                                        "Kilépés a programból (a mentetlen szerkesztésre rákérdez).")
        for item in (self.action_new_db, self.action_open_db):
            file_menu.addAction(item)
        file_menu.addMenu(self.recent_menu)
        file_menu.addSeparator()
        file_menu.addAction(self.action_save_as)
        file_menu.addSeparator()
        file_menu.addAction(self.action_import)
        file_menu.addAction(self.action_export)
        file_menu.addSeparator()
        file_menu.addAction(self.action_clear_db)
        file_menu.addSeparator()
        file_menu.addAction(self.action_settings)
        file_menu.addSeparator()
        file_menu.addAction(self.action_quit)

        page_menu = menubar.addMenu("&Oldal")
        self.action_new_page = self._action(
            "Új &oldal", lambda: self.topics.create_page(), "Ctrl+N",
            "Új oldal létrehozása a kijelölt mappába (vagy a kijelölt oldal mellé, kijelölés nélkül a gyökérbe).")
        self.action_new_folder = self._action(
            "Új &mappa", lambda: self.topics.create_folder(), "Ctrl+Shift+N",
            "Új mappa létrehozása a témafában.")
        self.action_rename = self._action(
            "Át&nevezés\tF2", lambda: self.topics.rename_selected(),
            tip="A fában kijelölt oldal vagy mappa átnevezése.")
        self.action_delete = self._action(
            "&Törlés (Kuka)\tDel", lambda: self.topics.delete_selected(),
            tip="A kijelölt oldal vagy mappa a Kukába kerül; onnan visszaállítható.")
        self.action_edit = self._action(
            "&Szerkesztés", self.view.start_editing, "Ctrl+E",
            "A megnyitott oldal szerkesztésének megkezdése (formázó eszköztárral).")
        self.action_save = self._action(
            "&Mentés", self.view.save_current, QKeySequence.StandardKey.Save,
            "Az oldal módosításainak mentése; a szerkesztésben maradsz.")
        self.action_done = self._action(
            "&Kész (mentés és kilépés a szerkesztésből)", self.view.finish_editing, "Ctrl+Return",
            "Az oldal mentése és kilépés a szerkesztésből.")
        self.action_cancel = self._action(
            "Szerkesztés &elvetése", self.view.cancel_editing,
            tip="A mentetlen módosítások elvetése és kilépés a szerkesztésből.")
        self.action_history = self._action(
            "Korábbi á&llapotok…", self.show_history,
            tip="Az oldal korábbi mentései (utolsó 10) előnézettel; bármelyikre visszaállíthatod.")
        self.action_replace = self._action(
            "Tartalom cseré&je fájlból…", self.replace_page_from_file,
            tip="A megnyitott oldal tartalmának lecserélése egy HTML fájléra (a régi állapot megmarad az előzményekben).")
        self.action_trash = self._action(
            "&Kuka…", self.show_trash,
            tip="A törölt oldalak és mappák: visszaállítás, végleges törlés, Kuka ürítése.")
        for a in (self.action_new_page, self.action_new_folder, self.action_rename, self.action_delete):
            page_menu.addAction(a)
        page_menu.addSeparator()
        for a in (self.action_edit, self.action_save, self.action_done, self.action_cancel):
            page_menu.addAction(a)
        page_menu.addSeparator()
        page_menu.addAction(self.action_history)
        page_menu.addAction(self.action_replace)
        page_menu.addAction(self.action_trash)

        # Kezdőoldal: csak az eszköztáron/szalagon van gomb (a menüben nem); a gyorsbillentyű akkor is
        # működjön, ha az eszköztár rejtett (szalag mód), ezért az ablakhoz is hozzáadjuk (lásd _create_toolbars)
        self.action_home = self._action(
            "&Kezdőoldal", self.go_home, "Alt+Home",
            "Vissza az Üdvözöllek! kezdőoldalra, bárhol is állsz (a témafát összecsukja, ha így van beállítva).")
        self.action_home.setIconText("Kezdőoldal")

        view_menu = menubar.addMenu("&Nézet")
        self.action_mode_ribbon = self._action(
            "&Szalag mód", lambda: self.set_toolbar_mode("ribbon"),
            tip="Modern, Office-szerű szalag a menüsor helyett (fülek és nagy gombok).")
        self.action_mode_menubar = self._action(
            "&Menüsor mód (klasszikus)", lambda: self.set_toolbar_mode("menubar"),
            tip="Klasszikus menüsor, alatta kis gombos eszköztárral.")
        self.mode_group = QActionGroup(self)
        self.mode_group.setExclusive(True)
        for action in (self.action_mode_ribbon, self.action_mode_menubar):
            action.setCheckable(True)
            self.mode_group.addAction(action)
            view_menu.addAction(action)

        help_menu = menubar.addMenu("&Súgó")
        self.action_help = self._action("&Súgó", self.show_help, QKeySequence.StandardKey.HelpContents,
                                        "A program súgója (később készül el).")
        self.action_db_info = self._action(
            "&Adatbázis információ…", self.show_db_info,
            tip="Hol van a program adatbázisa, melyik .db fájllal egyezik, és mi van benne.")
        self.action_log = self._action(
            "Alkalmazás&napló…", self.show_log,
            tip="A program naplója (fájlba is íródik): események, figyelmeztetések, hibák; a naplózási szint állítható.")
        self.action_about = self._action("&Névjegy", self.show_about, tip="Információk a programról.")
        help_menu.addAction(self.action_help)
        help_menu.addAction(self.action_db_info)
        help_menu.addAction(self.action_log)
        help_menu.addSeparator()
        help_menu.addAction(self.action_about)

        for menu in (file_menu, page_menu, view_menu, help_menu):
            menu.setToolTipsVisible(True)

    # ------------------------------------------------------------------
    # Eszköztár: klasszikus (menüsor + kis gombos eszköztár) vagy szalag
    # ------------------------------------------------------------------
    def _create_toolbars(self) -> None:
        # A szalag gombjainak felirata: rövid, mnemonic- és gyorsbillentyű-jelölés nélkül
        for action, label in ((self.action_rename, "Átnevezés"), (self.action_delete, "Törlés"),
                              (self.action_done, "Kész"), (self.action_cancel, "Elvetés"),
                              (self.action_replace, "Tartalom cseréje"), (self.action_clear_db, "Adatbázis ürítése"),
                              (self.action_new_db, "Új adatbázis"), (self.action_open_db, "Adatbázis betöltése"),
                              (self.action_save_as, "Adatbázis mentése"), (self.action_import, "Importálás"),
                              (self.action_export, "Exportálás"), (self.action_history, "Korábbi állapotok"),
                              (self.action_mode_ribbon, "Szalag mód"), (self.action_mode_menubar, "Menüsor mód"),
                              (self.action_db_info, "Adatbázis információ"), (self.action_log, "Alkalmazásnapló")):
            action.setIconText(label)
        apply_action_icons(self, effective_dark())        # ikonok: rendszer ikontéma, Qt tartalékkal

        # --- klasszikus eszköztár: kisebb gombok (ikonokat később QSS-sel kaphatnak)
        self.classic_toolbar = QToolBar("Eszköztár", self)
        self.classic_toolbar.setObjectName("classicToolbar")
        self.classic_toolbar.setMovable(False)
        self.classic_toolbar.setFloatable(False)
        self.classic_toolbar.setIconSize(QSize(18, 18))
        self.classic_toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.classic_toolbar.addAction(self.action_home)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.classic_toolbar)

        # --- szalag
        r = self.ribbon
        tab = r.add_tab("Fő")
        r.add_action_button(tab, self.action_home)
        r.add_separator(tab)
        r.add_action_button(tab, self.action_new_page)
        r.add_action_button(tab, self.action_new_folder)
        r.add_separator(tab)
        for a in (self.action_edit, self.action_save, self.action_done, self.action_cancel):
            r.add_action_button(tab, a)
        tab = r.add_tab("Oldal")
        r.add_action_button(tab, self.action_rename)
        r.add_action_button(tab, self.action_delete)
        r.add_separator(tab)
        r.add_action_button(tab, self.action_history)
        r.add_action_button(tab, self.action_replace)
        r.add_separator(tab)
        r.add_action_button(tab, self.action_trash)
        tab = r.add_tab("Adatbázis")
        for a in (self.action_new_db, self.action_open_db, self.action_save_as):
            r.add_action_button(tab, a)
        r.add_separator(tab)
        r.add_action_button(tab, self.action_import)
        r.add_action_button(tab, self.action_export)
        r.add_separator(tab)
        r.add_action_button(tab, self.action_clear_db)
        tab = r.add_tab("Nézet")
        r.add_action_button(tab, self.action_mode_ribbon)
        r.add_action_button(tab, self.action_mode_menubar)
        tab = r.add_tab("Súgó")
        r.add_action_button(tab, self.action_help)
        r.add_action_button(tab, self.action_db_info)
        r.add_action_button(tab, self.action_log)
        r.add_action_button(tab, self.action_about)

        file_menu = QMenu(self)                           # a szalag Fájl gombjának lenyíló menüje
        file_menu.setToolTipsVisible(True)
        for a in (self.action_new_db, self.action_open_db):
            file_menu.addAction(a)
        file_menu.addMenu(self.recent_menu)
        file_menu.addAction(self.action_save_as)
        file_menu.addSeparator()
        file_menu.addAction(self.action_settings)
        file_menu.addSeparator()
        file_menu.addAction(self.action_quit)
        r.file_btn.setMenu(file_menu)
        self.ribbon_file_menu = file_menu

        # Minden művelet az ablakhoz is tartozik: a gyorsbillentyűk akkor is működnek, ha a menüsor
        # (szalag módban) vagy az eszköztár rejtett
        for action in self.findChildren(QAction):
            if action.parent() is self:                   # a szabványos billentyűk (pl. Kilépés) is idetartoznak
                self.addAction(action)

        self.load_toolbar_mode()

    @staticmethod
    def saved_toolbar_mode() -> str:
        mode = str(QSettings().value("ui/toolbar_mode", "menubar"))
        return mode if mode in ("menubar", "ribbon") else "menubar"

    def load_toolbar_mode(self) -> None:
        self.set_toolbar_mode(self.saved_toolbar_mode(), save=False)

    def set_toolbar_mode(self, mode: str, save: bool = True) -> None:
        """"menubar": menüsor + kis gombos eszköztár; "ribbon": szalag a menüsor helyett.
        A választást a program megjegyzi, és mindig azzal indul."""
        if mode not in ("menubar", "ribbon"):
            mode = "menubar"
        if save:
            QSettings().setValue("ui/toolbar_mode", mode)
            log.info("Eszköztár mód: %s", "szalag" if mode == "ribbon" else "menüsor")
        is_ribbon = mode == "ribbon"
        self.menuBar().setVisible(not is_ribbon)
        self.classic_toolbar.setVisible(not is_ribbon)
        self.ribbon.setVisible(is_ribbon)
        self.action_mode_ribbon.setChecked(is_ribbon)
        self.action_mode_menubar.setChecked(not is_ribbon)
        self.toolbar_mode_changed.emit(mode)

    def _rebuild_recent_menu(self) -> None:
        self.recent_menu.clear()
        paths = recent_databases()
        for path in paths:
            action = self.recent_menu.addAction(path.name)
            action.setToolTip(f"Betöltés a programba: {path}")
            action.setStatusTip(f"Betöltés a programba: {path}")
            action.triggered.connect(lambda _c=False, p=path: self.open_database(p))
        if not paths:
            none = self.recent_menu.addAction("(nincs)")
            none.setEnabled(False)
            none.setToolTip("Még nincs korábban megnyitott adatbázis.")
            none.setStatusTip("Még nincs korábban megnyitott adatbázis.")
        else:
            self.recent_menu.addSeparator()
            clear = self.recent_menu.addAction(
                "Lista törlése", lambda: (clear_recent(), self._rebuild_recent_menu()))
            clear.setToolTip("A legutóbbi adatbázisok listájának törlése (a fájlok megmaradnak).")
            clear.setStatusTip("A legutóbbi adatbázisok listájának törlése (a fájlok megmaradnak).")

    def _update_actions(self) -> None:
        v = self.view
        has_store = self.store is not None
        has_sel = has_store and self.topics.selected_id() is not None
        page_open = v.is_editable()
        for a in (self.action_new_page, self.action_new_folder, self.action_trash,
                  self.action_save_as, self.action_import, self.action_export, self.action_clear_db):
            a.setEnabled(has_store)
        self.action_rename.setEnabled(has_sel)
        self.action_delete.setEnabled(has_sel)
        self.action_edit.setEnabled(page_open and not v.edit_mode)
        self.action_save.setEnabled(v.edit_mode)
        self.action_done.setEnabled(v.edit_mode)
        self.action_cancel.setEnabled(v.edit_mode)
        self.action_history.setEnabled(page_open and not v.edit_mode)
        self.action_replace.setEnabled(page_open and not v.edit_mode)
        self.action_home.setEnabled(has_store and self.topics.home_page_id() is not None)

    # ------------------------------------------------------------------
    def go_home(self) -> bool:
        """Kezdőoldal: mindig az Üdvözöllek! oldalra (a gyökér első oldalára) visz, bárhol is állunk,
        és (beállítástól függően) összecsukja a témafát. Szerkesztés közben rákérdez a mentetlenre."""
        home = self.topics.home_page_id()
        if home is None:
            self.statusBar().showMessage("Még nincs oldal, amire a Kezdőoldal visszavihetne.", 6000)
            return False
        if not self.view.confirm_leave_edit():
            return False
        self.view.set_edit_mode(False)
        self.topics.search_bar.clear()                    # a szűrő ne rejtse el a kezdőoldalt
        if self.collapse_on_home():
            self.topics.collapse_all()
        self.topics.select_node(home)                     # kinyitja a kijelölt oldal szüleit, ha van
        self.view.load_node(home)
        log.debug("Kezdőoldal: #%s", home)
        return True

    @staticmethod
    def collapse_on_home() -> bool:
        """Összecsukja-e a Kezdőoldal a témafát? (Beállítások → Általános; alapból igen)"""
        value = QSettings().value("ui/collapse_tree_on_home", True)
        return value not in (False, "false", "0", 0)

    def show_db_info(self) -> None:
        DbInfoDialog(self.store, self).exec()

    def show_log(self) -> None:
        LogDialog(self).exec()

    def show_settings(self) -> None:
        dialog = SettingsDialog(self)
        dialog.theme_changed.connect(self.set_theme)
        dialog.toolbar_mode_changed.connect(self.set_toolbar_mode)
        dialog.exec()

    def set_theme(self, key: str) -> None:
        QSettings().setValue("theme", key)
        log.info("Téma: %s", key)
        apply_theme(QApplication.instance(), key)
        apply_action_icons(self, effective_dark())        # sötét témában világos ikonok
        self.topics.refresh_icons()
        self.view.toolbar.refresh_icons()

    def show_help(self) -> None:
        QMessageBox.information(self, "Súgó", "A program súgója később készül el.")

    def show_about(self) -> None:
        QMessageBox.about(self, f"Névjegy - {APP_NAME}", about_html())
