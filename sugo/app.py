"""Belépési pont: QApplication létrehozása, téma alkalmazása, főablak indítása."""
import sys

from PyQt5.QtCore import QSettings, qInstallMessageHandler
from PyQt5.QtWidgets import QApplication

from .main_window import MainWindow
from .theme import apply_theme, init_system_palette


def _qt_message_filter(mode, context, message):
    """Az ártalmatlan Wayland-figyelmeztetés elnyelése, a többi üzenet marad."""
    if "QWindow::requestActivate()" in message:
        return
    print(message, file=sys.stderr)


def main():
    qInstallMessageHandler(_qt_message_filter)
    app = QApplication(sys.argv)
    app.setApplicationName("debian-sugo")
    app.setOrganizationName("debian-sugo")
    init_system_palette(app)
    apply_theme(app, QSettings().value("theme", "auto"))
    window = MainWindow()
    window.show()
    return app.exec_()
