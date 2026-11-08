"""Főablak: menüsor, a témafa és a dokumentumnézet összekötése, adatbázis-kezelés."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from PyQt5.QtCore import QSettings
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (
    QAction, QActionGroup, QApplication, QFileDialog, QHBoxLayout, QMainWindow, QMenu, QMessageBox, QWidget,
)

from .config import APP_NAME, APP_VERSION, THEMES
from .dialogs import HistoryDialog, TrashDialog
from .document_view import DocumentView
from .exporter import export_html_folder
from .html_export import markdown_to_html
from .importer import import_folder, load_page_html
from .sample_help import populate_sample
from .store import Store, StoreError
from .theme import apply_theme
from .topic_tree import TopicTree
from .user_settings import add_recent, clear_recent, recent_databases

DB_FILTER = "Súgó-adatbázis (*.db);;Minden fájl (*)"


class MainWindow(QMainWindow):
    def __init__(self, store: Store):
        """store: a program saját munka-adatbázisa. A .db fájlok betöltése ebbe másolja a tartalmat,
        a mentés kiírja belőle; a fájlok maguk sosem élő adatbázisok."""
        super().__init__()
        self.store: Store = store
        self.setMinimumSize(1280, 900)

        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        self.topics = TopicTree(self)
        self.view = DocumentView(self)
        layout.addWidget(self.topics, 1)
        layout.addWidget(self.view, 3)

        self._create_menus()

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
        self.setWindowTitle(f"{APP_NAME} – {label}{suffix}")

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
                icon=QMessageBox.Warning) -> str | None:
        """Többgombos kérdés. buttons: (felirat, kulcs) párok, az utolsó a Mégse. A kiválasztott
        kulcsot adja vissza (None, ha az ablakot bezárták)."""
        box = QMessageBox(self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(text)
        box.setInformativeText(info)
        made = []
        for label, key in buttons:
            role = QMessageBox.RejectRole if key == "cancel" else QMessageBox.AcceptRole
            made.append((box.addButton(label, role), key))
        box.setDefaultButton(made[-1][0])
        box.exec_()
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
            QMessageBox.critical(self, "Adatbázis betöltése", str(e))
            return False
        if not self.view.confirm_leave_edit():
            return False
        if not self._confirm_replace("Adatbázis betöltése", "Betöltés (felülírás)",
                                     f"a betöltés felülírja a(z) {path.name} tartalmával."):
            return False
        self.view.set_edit_mode(False)
        try:
            self.store.replace_with(path)
            self.store.mark_synced(path)
        except (StoreError, OSError, sqlite3.Error) as e:
            QMessageBox.critical(self, "Adatbázis betöltése", str(e))
            return False
        add_recent(path)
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
                icon=QMessageBox.Question)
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
            QMessageBox.critical(self, "Új adatbázis", str(e))
            return False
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
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return answer == QMessageBox.Yes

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
                options=QFileDialog.DontConfirmOverwrite)          # a megerősítést mi kérjük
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
            QMessageBox.critical(self, "Adatbázis mentése", str(e))
            return False
        add_recent(path)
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
            QMessageBox.critical(self, "Importálás", f"Az importálás nem sikerült, semmi nem került be:\n{e}")
            return False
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
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return False
        try:
            html, _result = load_page_html(self.store, path)
            if html is None:
                raise StoreError("A fájl nem importálható.")
            self.store.save_page(self.view.node_id, html)
        except (StoreError, OSError, UnicodeDecodeError) as e:
            QMessageBox.critical(self, "Tartalom cseréje", str(e))
            return False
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
            QMessageBox.critical(self, "Adatbázis ürítése", str(e))
            return False
        self._after_content_replaced("Kiürítve")
        return True

    # ------------------------------------------------------------------
    # Kuka, előzmények
    # ------------------------------------------------------------------
    def show_trash(self) -> None:
        dialog = TrashDialog(self.store, self)
        dialog.changed.connect(lambda: (self.topics.reload(), self._on_tree_changed()))
        dialog.exec_()

    def show_history(self) -> None:
        if self.view.node_id is None or self.view.edit_mode:
            return
        dialog = HistoryDialog(self.store, self.view.node_id, self)
        dialog.exec_()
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
            "Adatbázis &betöltése…", self.open_database, QKeySequence.Open,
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
        self.action_quit = self._action("&Kilépés", self.close, QKeySequence.Quit,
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
            "&Mentés", self.view.save_current, QKeySequence.Save,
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

        view_menu = menubar.addMenu("&Nézet")
        theme_menu = view_menu.addMenu("&Téma")
        theme_menu.setToolTip("A program megjelenése: világos, sötét vagy a rendszerhez igazodó.")
        group = QActionGroup(self)
        group.setExclusive(True)
        self.theme_actions = {}
        for key, label in THEMES.items():
            action = QAction(label, self, checkable=True)
            tip = f"Téma: {label}"
            action.setToolTip(tip)
            action.setStatusTip(tip)
            action.triggered.connect(lambda _c, k=key: self.set_theme(k))
            group.addAction(action)
            theme_menu.addAction(action)
            self.theme_actions[key] = action
        current = QSettings().value("theme", "auto")
        self.theme_actions.get(current, self.theme_actions["auto"]).setChecked(True)

        help_menu = menubar.addMenu("&Súgó")
        help_menu.addAction(self._action("&Súgó", self.show_help, QKeySequence.HelpContents,
                                         "A program súgója (később készül el)."))
        help_menu.addSeparator()
        help_menu.addAction(self._action("&Névjegy", self.show_about, tip="Információk a programról."))

        for menu in (file_menu, page_menu, view_menu, theme_menu, help_menu):
            menu.setToolTipsVisible(True)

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

    # ------------------------------------------------------------------
    def set_theme(self, key: str) -> None:
        QSettings().setValue("theme", key)
        apply_theme(QApplication.instance(), key)
        self.view.toolbar.refresh_icons()

    def show_help(self) -> None:
        QMessageBox.information(self, "Súgó", "A program súgója később készül el.")

    def show_about(self) -> None:
        QMessageBox.about(
            self, f"Névjegy - {APP_NAME}",
            f"<h3>{APP_NAME}</h3><p>Verzió: {APP_VERSION}</p>"
            "<p>Magyar nyelvű Debian / Linux súgó és tudásbázis.</p>"
            "<p>Készítette: Szabó Gergely</p>")
