"""Főablak: menüsor, a témafa és a dokumentumnézet összekötése."""
from PyQt5.QtCore import QSettings
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (
    QAction, QActionGroup, QApplication, QHBoxLayout, QMainWindow, QMessageBox, QWidget,
)

from .config import APP_NAME, APP_VERSION, THEMES
from .content import CONTENT_TREE
from .document_view import DocumentView
from .theme import apply_theme
from .topic_tree import TopicTree


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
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
        self.view.state_changed.connect(self._update_actions)
        self.view.message.connect(lambda text, ms: self.statusBar().showMessage(text, ms))

        welcome = CONTENT_TREE["Üdvözöllek!"]
        self.view.load_file(welcome, "Üdvözöllek!")
        self.topics.select_path(welcome)

    # ------------------------------------------------------------------
    def open_topic(self, path, title):
        if path == self.view.current_path and not self.view.edit_mode:
            return
        if not self.view.confirm_leave_edit():
            self.topics.select_path(self.view.current_path)  # maradunk a szerkesztett oldalon
            return
        self.view.set_edit_mode(False)
        self.view.load_file(path, title)

    def closeEvent(self, event):
        event.accept() if self.view.confirm_leave_edit() else event.ignore()

    # ------------------------------------------------------------------
    # Menüsor
    # ------------------------------------------------------------------
    def _create_menus(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&Fájl")
        self.action_edit = QAction("&Szerkesztés", self)
        self.action_edit.setShortcut("Ctrl+E")
        self.action_edit.triggered.connect(self.view.start_editing)
        self.action_save = QAction("&Mentés", self)
        self.action_save.setShortcut(QKeySequence.Save)
        self.action_save.triggered.connect(self.view.save_current)
        self.action_done = QAction("&Kész (mentés és kilépés a szerkesztésből)", self)
        self.action_done.setShortcut("Ctrl+Return")
        self.action_done.triggered.connect(self.view.finish_editing)
        self.action_cancel = QAction("Szerkesztés &elvetése", self)
        self.action_cancel.triggered.connect(self.view.cancel_editing)
        for a in (self.action_edit, self.action_save, self.action_done, self.action_cancel):
            file_menu.addAction(a)
        file_menu.addSeparator()
        exit_action = QAction("&Kilépés", self)
        exit_action.setShortcut(QKeySequence.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        view_menu = menubar.addMenu("&Nézet")
        theme_menu = view_menu.addMenu("&Téma")
        group = QActionGroup(self)
        group.setExclusive(True)
        self.theme_actions = {}
        for key, label in THEMES.items():
            action = QAction(label, self, checkable=True)
            action.triggered.connect(lambda _c, k=key: self.set_theme(k))
            group.addAction(action)
            theme_menu.addAction(action)
            self.theme_actions[key] = action
        current = QSettings().value("theme", "auto")
        self.theme_actions.get(current, self.theme_actions["auto"]).setChecked(True)

        help_menu = menubar.addMenu("&Súgó")
        help_action = QAction("&Súgó", self)
        help_action.setShortcut(QKeySequence.HelpContents)
        help_action.triggered.connect(self.show_help)
        about_action = QAction("&Névjegy", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(help_action)
        help_menu.addSeparator()
        help_menu.addAction(about_action)

        self._update_actions()

    def _update_actions(self):
        v = self.view
        self.action_edit.setEnabled(not v.edit_mode and (v.is_editable() or v.can_create()))
        self.action_save.setEnabled(v.edit_mode)
        self.action_done.setEnabled(v.edit_mode)
        self.action_cancel.setEnabled(v.edit_mode)

    def set_theme(self, key):
        QSettings().setValue("theme", key)
        apply_theme(QApplication.instance(), key)
        self.view.toolbar.refresh_icons()

    def show_help(self):
        QMessageBox.information(self, "Súgó", "A program súgója később készül el.")

    def show_about(self):
        QMessageBox.about(
            self, f"Névjegy - {APP_NAME}",
            f"<h3>{APP_NAME}</h3><p>Verzió: {APP_VERSION}</p>"
            "<p>Magyar nyelvű Debian / Linux súgó és tudásbázis.</p>"
            "<p>Készítette: Szabó Gergely</p>")
