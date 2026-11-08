"""Belépési pont: QApplication, téma, adatbázis megnyitása/létrehozása, főablak."""
import sys
from pathlib import Path

from PyQt5.QtCore import QSettings, qInstallMessageHandler
from PyQt5.QtWidgets import QApplication, QMessageBox

from .main_window import MainWindow
from .sample_help import populate_sample
from .store import Store, StoreError
from .theme import apply_theme, init_system_palette
from .user_settings import default_db_path


def _qt_message_filter(mode, context, message):
    """Az ártalmatlan Wayland-figyelmeztetés elnyelése, a többi üzenet marad."""
    if "QWindow::requestActivate()" in message:
        return
    print(message, file=sys.stderr)


def open_working_store() -> Store:
    """A program saját munka-adatbázisa (~/.local/share/debian-sugo/sugo.db). Hiányzó esetén új,
    példa-súgóval. A .db fájlok betöltése ebbe másolja a tartalmat, a mentés kiírja belőle."""
    path = default_db_path()
    if path.exists():
        return Store.open(path)                  # sérült fájlnál StoreError: a hívó jelzi
    store = Store.create(path, name="Debian Súgó")
    populate_sample(store)
    store.mark_synced(None)                      # a kezdő példa-súgó nem számít "nem mentett" munkának
    return store


def main() -> int:
    qInstallMessageHandler(_qt_message_filter)
    app = QApplication(sys.argv)
    app.setApplicationName("debian-sugo")
    app.setOrganizationName("debian-sugo")
    init_system_palette(app)
    apply_theme(app, QSettings().value("theme", "auto"))

    try:
        store = open_working_store()
    except (StoreError, OSError) as e:
        QMessageBox.critical(None, "Debian Súgó",
                             f"A program adatbázisa nem nyitható meg:\n{e}\n\nHelye: {default_db_path()}")
        return 1
    window = MainWindow(store)
    window.show()
    if len(sys.argv) > 1:                        # debian-sugo.py fájl.db: betöltés a programba
        window.open_database(sys.argv[1])
    return app.exec_()
