"""Belépési pont: QApplication, téma, adatbázis megnyitása/létrehozása, főablak."""
import logging
import sys
from pathlib import Path

import PySide6
from PySide6.QtCore import QSettings, qInstallMessageHandler, qVersion
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import app_logging, icons
from .build_info import build_info
from .config import APP_NAME, ROOT_DIR
from .main_window import MainWindow
from .sample_help import populate_sample
from .store import Store, StoreError
from .theme import apply_theme, init_system_palette
from .user_settings import default_db_path

log = logging.getLogger(__name__)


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


# Csatorna -> csomag/.desktop neve (a packaging/deb/build_deb.sh ugyanezt a nevet adja a .desktop fájlnak
# és az ikonnak). Waylandon a Wayland app-id = a .desktop fájl neve; ebből találja meg a shell az ikont.
_DESKTOP_IDS = {"stable": "debian-sugo", "preview": "debian-sugo-preview", "dev": "debian-sugo-dev"}


def _setup_app_identity(app: QApplication, channel: str) -> None:
    """Wayland app-id + ablak-/tálcaikon. Az app-id nélkül a Qt a futtatható nevét ('python3') használja,
    így a shell nem párosítja a .desktop fájllal, és az ikon hiányzik a címsorból és a panelről."""
    desktop_id = _DESKTOP_IDS.get(channel, "debian-sugo")
    QGuiApplication.setDesktopFileName(desktop_id)
    icon = QIcon.fromTheme(desktop_id)                      # telepített csomag: hicolor ikon
    if icon.isNull():                                       # forrásból futtatva: a repó logója
        icon = QIcon(str(ROOT_DIR / "debian-help-logo.png"))
    app.setWindowIcon(icon)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("debian-sugo")
    app.setOrganizationName("debian-sugo")
    app_logging.setup_logging(app_logging.saved_level())
    app_logging.install_excepthook()
    qInstallMessageHandler(app_logging.qt_message_handler)        # a Qt üzenetei is a naplóba
    info = build_info()
    build = ", ".join(x for x in (info["channel"], info["branch"], info["commit"]) if x)
    log.info("=== %s %s [%s] indul (Python %s, Qt %s, PySide %s) ===", APP_NAME, info["version"], build,
             sys.version.split()[0], qVersion(), PySide6.__version__)
    log.info("Program könyvtára: %s", Path(__file__).resolve().parent.parent)
    log.info("Beállítások fájlja: %s (%s)", app_logging.settings_file(),
             "írható" if app_logging.settings_writable() else "NEM írható, a beállítások nem mentődnek!")
    log.info("Adat- és naplómappa: %s", app_logging.default_log_dir().parent)
    if not app_logging.settings_writable():
        log.error("A beállítások fájlja nem írható: %s", app_logging.settings_file())
    icons.setup_icon_theme()                                      # rendszer ikontéma (KDE/GTK) a venv-es Qt-nak
    _setup_app_identity(app, info["channel"])                     # Wayland app-id + ablakikon (az ikontéma után)
    init_system_palette(app)
    apply_theme(app, QSettings().value("theme", "auto"))

    try:
        store = open_working_store()
    except (StoreError, OSError) as e:
        log.error("A program adatbázisa nem nyitható meg (%s): %s", default_db_path(), e)
        QMessageBox.critical(None, "Debian Súgó",
                             f"A program adatbázisa nem nyitható meg:\n{e}\n\nHelye: {default_db_path()}")
        app_logging.shutdown_logging()
        return 1
    log.info("A program adatbázisa: %s (%s)", store.path, store.sync_info()["file"] or "nincs fájlhoz kötve")
    window = MainWindow(store)
    window.show()
    if len(sys.argv) > 1:                        # debian-sugo.py fájl.db: betöltés a programba
        log.info("Parancssori fájl betöltése: %s", sys.argv[1])
        window.open_database(sys.argv[1])
    code = app.exec()
    log.info("=== %s kilép (kód: %s) ===", APP_NAME, code)
    app_logging.shutdown_logging()
    return code
