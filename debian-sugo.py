#!/usr/bin/env python3

import sys
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QMainWindow,
    QTreeWidget, QTextBrowser, QLineEdit, QPushButton, QTextEdit,
    QStackedLayout, QFrame, QTreeWidgetItem, QMessageBox, QAction,
    QActionGroup, QStyleFactory
)
from pathlib import Path
from PyQt5.QtCore import Qt, QSettings, qInstallMessageHandler
from PyQt5.QtGui import QPalette, QColor, QKeySequence
import os

# Importáljuk az odfpy könyvtárat a .odt fájlok olvasásához
# Ezt telepítened kell a pip-pel: pip install odfpy
try:
    from odf.opendocument import load
    from odf.text import P
    ODF_LOAD_SUCCESS = True
except ImportError:
    ODF_LOAD_SUCCESS = False
    print("Figyelem: Az 'odfpy' könyvtár nem található. .odt fájlok nem olvashatók.")

SCRIPT_DIR = Path(__file__).parent
THEME_DIR = SCRIPT_DIR / "themes"
APP_NAME = "Debian Súgó"
APP_VERSION = "0.1"

# Témák: azonosító -> megjelenített név
THEMES = {
    "auto": "Automatikus (rendszer szerint)",
    "light": "Világos",
    "dark": "Sötét",
}

# A hierarchikus tartalom "fája"
# Beágyazott szótár a hierarchikus menüstruktúra ábrázolására
CONTENT_TREE = {
    "Üdvözöllek!": SCRIPT_DIR / "sources" / "welcome.html",
    "Rendszerbeállítások": {
        "Debian telepítése": SCRIPT_DIR / "sources" / "installation.html",
        "Asztali felületek": SCRIPT_DIR / "sources" / "desktop" / "desktops.html",
        "Audio beállítások": SCRIPT_DIR / "sources" / "audio" / "audio.html",
        "Kijelzők beállításai": SCRIPT_DIR / "sources" / "display" / "displays.html",
        "Samba beállítások": SCRIPT_DIR / "sources" / "samba" / "samba.html",
        "Tudásbázis - Xorg vs. Wayland": SCRIPT_DIR / "sources" / "display" / "xorg-vs-wayland.html",
    },
    "Alkalmazások": {
        "Firefox beállítások": SCRIPT_DIR / "sources" / "firefox" / "firefox.html",
        "Conky használata": SCRIPT_DIR / "sources" / "conky" / "conky.html",
        "Játékok": { # alkategória játékoknak
            "Crysis": SCRIPT_DIR / "sources" / "games" / "crysis.html",
            "Grand Theft Auto": {
                "GTA San Andreas": SCRIPT_DIR / "sources" / "games" / "gta_san_andreas.html",
                "GTA Vice City": SCRIPT_DIR / "sources" / "games" / "gta_vice_city.html"
            },
            "Harry Potter": {
                "Harry Potter és a Bölcsek köve": SCRIPT_DIR / "sources" / "games" / "harry_potter_bolcsek_kove.html",
                "Harry Potter és a Titkok Kamrája": SCRIPT_DIR / "sources" / "games" / "harry_potter_titkok_kamraja.html"
            }
        },
        "Szoftverforrások": SCRIPT_DIR / "sources" / "software" / "sources.md",
    },
    "Programozás & Scriptelés": {
        "Python": {
                "Első lépések": SCRIPT_DIR / "sources" / "python" / "python-begin.html",
                "Alap parancsok": SCRIPT_DIR / "sources" / "python" / "python_basic_commands.html"
            },
        "HTML forráskód": {
                "Alap parancsok": SCRIPT_DIR / "sources" / "html" / "html_uses.html",
                "Bővebb alapok": SCRIPT_DIR / "sources" / "html" / "html_uses_extended.html",
                "Űrlapok": SCRIPT_DIR / "sources" / "html" / "html_forms.html",
                "CSS": SCRIPT_DIR / "sources" / "html" / "html_css.html"
            },
        "Bash-script parancsok": SCRIPT_DIR / "sources" / "bash" / "bash.md",
        "Telepítő-script leírás": SCRIPT_DIR / "sources" / "installer_script" / "installer_script.md"
         },
    "Egyéb": {
        "Hasznos terminál parancsok": SCRIPT_DIR / "sources" / "useful_commands" / "useful_commands.html",
        "KDE Menü": SCRIPT_DIR / "sources" / "Kmenu" / "kmenu.html"
    } 
}

def _qt_message_filter(mode, context, message):
    """Az ártalmatlan Wayland-figyelmeztetés elnyelése, a többi üzenet marad."""
    if "QWindow::requestActivate()" in message:
        return
    print(message, file=sys.stderr)


# ----------------------------------------------------------------------
# Témakezelés (Fusion stílus + QSS + paletta)
# ----------------------------------------------------------------------
_SYSTEM_PALETTE = None  # a rendszer eredeti palettája, az automatikus módhoz


def make_dark_palette():
    p = QPalette()
    p.setColor(QPalette.Window, QColor("#2b2d31"))
    p.setColor(QPalette.WindowText, QColor("#e3e5e8"))
    p.setColor(QPalette.Base, QColor("#1e1f22"))
    p.setColor(QPalette.AlternateBase, QColor("#2b2d31"))
    p.setColor(QPalette.ToolTipBase, QColor("#1e1f22"))
    p.setColor(QPalette.ToolTipText, QColor("#e3e5e8"))
    p.setColor(QPalette.Text, QColor("#e3e5e8"))
    p.setColor(QPalette.Button, QColor("#35373c"))
    p.setColor(QPalette.ButtonText, QColor("#e3e5e8"))
    p.setColor(QPalette.BrightText, QColor("#ff6b6b"))
    p.setColor(QPalette.Link, QColor("#6ea8fe"))
    p.setColor(QPalette.Highlight, QColor("#3b6fd4"))
    p.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    p.setColor(QPalette.PlaceholderText, QColor("#8b8f96"))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor("#6b6f76"))
    return p


def make_light_palette():
    p = QPalette()
    p.setColor(QPalette.Window, QColor("#f2f3f5"))
    p.setColor(QPalette.WindowText, QColor("#1f2328"))
    p.setColor(QPalette.Base, QColor("#ffffff"))
    p.setColor(QPalette.AlternateBase, QColor("#f2f3f5"))
    p.setColor(QPalette.ToolTipBase, QColor("#ffffff"))
    p.setColor(QPalette.ToolTipText, QColor("#1f2328"))
    p.setColor(QPalette.Text, QColor("#1f2328"))
    p.setColor(QPalette.Button, QColor("#e6e8eb"))
    p.setColor(QPalette.ButtonText, QColor("#1f2328"))
    p.setColor(QPalette.BrightText, QColor("#d1242f"))
    p.setColor(QPalette.Link, QColor("#0b5fd0"))
    p.setColor(QPalette.Highlight, QColor("#2f6fe0"))
    p.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    p.setColor(QPalette.PlaceholderText, QColor("#7a808a"))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor("#9aa0a8"))
    return p


def system_is_dark():
    pal = _SYSTEM_PALETTE or QApplication.palette()
    return pal.color(QPalette.Window).lightness() < 128


def apply_theme(app, key):
    """Téma alkalmazása: 'auto' | 'light' | 'dark'."""
    if key not in THEMES:
        key = "auto"
    effective = ("dark" if system_is_dark() else "light") if key == "auto" else key

    app.setStyle(QStyleFactory.create("Fusion"))
    app.setPalette(make_dark_palette() if effective == "dark" else make_light_palette())

    qss_file = THEME_DIR / f"{effective}.qss"
    try:
        app.setStyleSheet(qss_file.read_text(encoding="utf-8"))
    except OSError as e:
        print(f"Figyelem: a témafájl nem olvasható ({qss_file}): {e}")
        app.setStyleSheet("")


class DebianSugoApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.initUI()
        self.expand_all_items()

    # ------------------------------------------------------------------
    # Menüsor
    # ------------------------------------------------------------------
    def create_menus(self):
        menubar = self.menuBar()

        # Fájl
        file_menu = menubar.addMenu("&Fájl")
        exit_action = QAction("&Kilépés", self)
        exit_action.setShortcut(QKeySequence.Quit)
        exit_action.setStatusTip("Kilépés a programból")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Nézet > Téma
        view_menu = menubar.addMenu("&Nézet")
        theme_menu = view_menu.addMenu("&Téma")
        self.theme_group = QActionGroup(self)
        self.theme_group.setExclusive(True)
        self.theme_actions = {}
        for key, label in THEMES.items():
            action = QAction(label, self, checkable=True)
            action.triggered.connect(lambda _checked, k=key: self.set_theme(k))
            self.theme_group.addAction(action)
            theme_menu.addAction(action)
            self.theme_actions[key] = action
        current = QSettings().value("theme", "auto")
        self.theme_actions.get(current, self.theme_actions["auto"]).setChecked(True)

        # Súgó
        help_menu = menubar.addMenu("&Súgó")
        help_action = QAction("&Súgó", self)
        help_action.setShortcut(QKeySequence.HelpContents)
        help_action.triggered.connect(self.show_help)
        help_menu.addAction(help_action)
        help_menu.addSeparator()
        about_action = QAction("&Névjegy", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def set_theme(self, key):
        QSettings().setValue("theme", key)
        apply_theme(QApplication.instance(), key)

    def show_help(self):
        QMessageBox.information(self, "Súgó", "A program súgója később készül el.")

    def show_about(self):
        QMessageBox.about(
            self, f"Névjegy - {APP_NAME}",
            f"<h3>{APP_NAME}</h3>"
            f"<p>Verzió: {APP_VERSION}</p>"
            "<p>Magyar nyelvű Debian / Linux súgó és tudásbázis.</p>"
            "<p>Készítette: Szabó Gergely</p>"
        )

    def expand_all_items(self):
        self.topic_list.expandAll()

    def initUI(self):
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1280, 900)

        central = QWidget(self)
        self.setCentralWidget(central)
        self.main_layout = QHBoxLayout()
        central.setLayout(self.main_layout)

        self.create_menus()

        left_panel = QVBoxLayout()
        self.search_bar = QLineEdit(self)
        self.search_bar.setPlaceholderText("Keresés...")
        self.search_bar.textChanged.connect(self.filter_list)
        left_panel.addWidget(self.search_bar)

        self.expand_button = QPushButton("Kibontás", self)
        self.expand_button.clicked.connect(self.expand_all_items)
        left_panel.addWidget(self.expand_button)

        self.topic_list = QTreeWidget(self)
        self.topic_list.setHeaderLabels(["Témakörök"])
        self.topic_list.itemClicked.connect(self.display_content)
        left_panel.addWidget(self.topic_list)

        # Rekurzív fa építése a hierarchikus adatokból
        self.build_tree(self.topic_list, CONTENT_TREE)

        right_panel = QVBoxLayout()
        self.content_stack = QStackedLayout()

        self.content_display = QTextBrowser(self)
        self.content_stack.addWidget(self.content_display)

        self.editor = QTextEdit(self)
        self.content_stack.addWidget(self.editor)

        self.edit_button = QPushButton("Szerkesztés", self)
        self.edit_button.clicked.connect(self.toggle_edit_mode)

        # A mentés gomb alapból rejtve van
        self.save_button = QPushButton("Mentés", self)
        self.save_button.clicked.connect(self.save_and_revert)
        self.save_button.hide()

        right_panel.addLayout(self.content_stack)
        right_panel.addWidget(self.edit_button)
        right_panel.addWidget(self.save_button)

        self.main_layout.addLayout(left_panel, 1)
        self.main_layout.addLayout(right_panel, 3)

        self.display_content_by_name("Üdvözöllek!")

    def build_tree(self, parent_item, data):
        for key, value in data.items():
            if isinstance(value, dict):
                # Ez egy kategória (egy al-szótár), létrehozunk egy új ágat
                category_item = QTreeWidgetItem(parent_item, [key])
                # Rekurzív hívás a beágyazott szótárhoz
                self.build_tree(category_item, value)
            else:
                # Ez egy témakör (egy Path objektum), létrehozunk egy levelet
                topic_item = QTreeWidgetItem(parent_item, [key])
                topic_item.setData(0, Qt.UserRole, value)

    def display_content_by_name(self, topic_name):
        # A file_path lekérése a "lapos" CONTENT_TREE-ből
        # NOTE: Ez a függvény nem támogatja a hierarchiát, csak a legfelső szintet
        file_path = CONTENT_TREE.get(topic_name)
        if not file_path:
            # Itt lehetne egy rekurzív keresést is megvalósítani,
            # de a display_content függvény a jobb megoldás
            self.content_display.setHtml("A tartalomfájl nem található.")
            return

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                self.content_display.setHtml(content)
        except FileNotFoundError:
            self.content_display.setHtml(f"Hiba: a fájl **{file_path.name}** nem található.")
        # Frissítjük a szerkesztés gombot, ha tartalom van
        self.edit_button.setEnabled(True)


    def filter_list(self, text):
        search_text = text.lower()
        root = self.topic_list.invisibleRootItem()
        for i in range(root.childCount()):
            item = root.child(i)
            is_match = self.filter_subtree(item, search_text)
            item.setHidden(not is_match)

    def filter_subtree(self, item, search_text):
        topic_name = item.text(0).lower()
        is_match = search_text in topic_name

        # Rekurzív keresés az alkategóriákban
        for i in range(item.childCount()):
            child_item = item.child(i)
            if self.filter_subtree(child_item, search_text):
                is_match = True
                item.setExpanded(True)

        # Ha nincs találat a névben és ez egy levél (nem kategória),
        # megnézzük a fájl tartalmát
        if not is_match and item.data(0, Qt.UserRole):
            file_path = item.data(0, Qt.UserRole)
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read().lower()
                    if search_text in content:
                        is_match = True
            except FileNotFoundError:
                pass

        if not is_match:
            item.setExpanded(False)

        item.setHidden(not is_match)
        return is_match

    def display_content(self, item, column=None):
        file_path = item.data(0, Qt.UserRole)

        if isinstance(file_path, Path):
            self.content_stack.setCurrentIndex(0)

            # Ellenőrizzük a fájl kiterjesztését
            if file_path.suffix == ".odt":
                if ODF_LOAD_SUCCESS:
                    try:
                        doc = load(file_path.as_posix())
                        odt_text = ""
                        for paragraph in doc.getElementsByType(P):
                            # ITT A VÉGLEGES JAVÍTÁS
                            odt_text += paragraph.text_content() + "\n\n"
                        self.content_display.setPlainText(odt_text)

                        # .odt fájlok szerkesztése nem engedélyezett
                        self.edit_button.setEnabled(False)
                        self.edit_button.setToolTip("A .odt fájlokat nem lehet szerkeszteni")
                    except Exception as e:
                        QMessageBox.critical(self, "Hiba", f".odt fájl olvasási hiba: {e}")
                        self.content_display.setPlainText("Hiba a .odt fájl olvasásakor.")
                else:
                    self.content_display.setPlainText("Az 'odfpy' könyvtár hiányzik. Kérjük telepítse a pip segítségével.")
                self.edit_button.setEnabled(False)

            elif file_path.suffix == ".html":
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        self.content_display.setHtml(content)
                except FileNotFoundError:
                    self.content_display.setHtml(f"Hiba: a fájl **{file_path.name}** nem található.")

                # HTML fájlok szerkesztése engedélyezett
                self.edit_button.setEnabled(True)
                self.edit_button.setToolTip("")

            elif file_path.suffix == ".md":
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        self.content_display.setMarkdown(content)
                except FileNotFoundError:
                    self.content_display.setMarkdown(f"Hiba: a fájl **{file_path.name}** nem található.")

                # Markdown fájlok szerkesztése engedélyezett
                self.edit_button.setEnabled(True)
                self.edit_button.setToolTip("")

            else:
                self.content_display.setPlainText("A fájl formátuma nem támogatott.")
                self.edit_button.setEnabled(False)


        else:
            item.setExpanded(not item.isExpanded())


    def toggle_edit_mode(self):
        current_item = self.topic_list.currentItem()

        if self.content_stack.currentIndex() == 0:
            if current_item is None:
                QMessageBox.warning(self, "Figyelem", "Nincs kiválasztott téma a szerkesztéshez!")
                return

            file_path = current_item.data(0, Qt.UserRole)
            if not isinstance(file_path, Path):
                QMessageBox.warning(self, "Figyelem", "Kategóriát nem lehet szerkeszteni!")
                return

            if file_path.suffix == ".odt":
                QMessageBox.warning(self, "Figyelem", ".odt fájlokat nem lehet szerkeszteni!")
                return

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.editor.setPlainText(f.read())
                self.content_stack.setCurrentIndex(1)
                self.edit_button.hide()
                self.save_button.show()
            except Exception as e:
                QMessageBox.critical(self, "Hiba", f"Hiba a fájl megnyitásakor szerkesztéshez: {e}")

        else:
            self.save_and_revert()

    def save_and_revert(self):
        current_item = self.topic_list.currentItem()
        if current_item is None:
            QMessageBox.warning(self, "Figyelem", "Nincs kiválasztott téma a mentéshez!")
            return

        file_path = current_item.data(0, Qt.UserRole)
        if not isinstance(file_path, Path):
            QMessageBox.warning(self, "Figyelem", "Kategóriát nem lehet menteni!")
            return

        # Mentés ellenőrzése, csak Markdown és HTML fájlokat mentünk
        if file_path.suffix in (".md", ".html"):
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(self.editor.toPlainText())
            except Exception as e:
                QMessageBox.critical(self, "Hiba", f"Hiba a fájl mentésekor: {e}")
        else:
            QMessageBox.critical(self, "Hiba", "Csak .md és .html fájlokat lehet menteni!")

        self.content_stack.setCurrentIndex(0)
        self.edit_button.show()
        self.save_button.hide()
        self.display_content(current_item)


if __name__ == "__main__":
    qInstallMessageHandler(_qt_message_filter)
    app = QApplication(sys.argv)
    app.setApplicationName("debian-sugo")
    app.setOrganizationName("debian-sugo")
    _SYSTEM_PALETTE = QPalette(app.palette())
    apply_theme(app, QSettings().value("theme", "auto"))
    window = DebianSugoApp()
    window.show()
    sys.exit(app.exec_())
