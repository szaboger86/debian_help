"""Témakezelés: Fusion stílus + QSS + paletta (világos / sötét / automatikus)."""
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import QApplication, QStyleFactory

from .config import THEME_DIR, THEMES

_SYSTEM_PALETTE = None  # a rendszer eredeti palettája, az automatikus módhoz


def init_system_palette(app):
    """Az induláskori (rendszer) paletta elmentése - a téma alkalmazása előtt hívandó."""
    global _SYSTEM_PALETTE
    _SYSTEM_PALETTE = QPalette(app.palette())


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
