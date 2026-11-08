"""Témakezelés: Fusion stílus + QSS + paletta (világos / sötét / automatikus)."""
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory

from .config import THEME_DIR, THEMES

_SYSTEM_PALETTE = None  # a rendszer eredeti palettája, az automatikus módhoz
_EFFECTIVE_DARK = False  # az éppen érvényes téma sötét-e (az ikonok színezéséhez)


def init_system_palette(app):
    """Az induláskori (rendszer) paletta elmentése - a téma alkalmazása előtt hívandó."""
    global _SYSTEM_PALETTE
    _SYSTEM_PALETTE = QPalette(app.palette())


def make_dark_palette():
    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, QColor("#2b2d31"))
    p.setColor(QPalette.ColorRole.WindowText, QColor("#e3e5e8"))
    p.setColor(QPalette.ColorRole.Base, QColor("#1e1f22"))
    p.setColor(QPalette.ColorRole.AlternateBase, QColor("#2b2d31"))
    p.setColor(QPalette.ColorRole.ToolTipBase, QColor("#1e1f22"))
    p.setColor(QPalette.ColorRole.ToolTipText, QColor("#e3e5e8"))
    p.setColor(QPalette.ColorRole.Text, QColor("#e3e5e8"))
    p.setColor(QPalette.ColorRole.Button, QColor("#35373c"))
    p.setColor(QPalette.ColorRole.ButtonText, QColor("#e3e5e8"))
    p.setColor(QPalette.ColorRole.BrightText, QColor("#ff6b6b"))
    p.setColor(QPalette.ColorRole.Link, QColor("#6ea8fe"))
    p.setColor(QPalette.ColorRole.Highlight, QColor("#3b6fd4"))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    p.setColor(QPalette.ColorRole.PlaceholderText, QColor("#8b8f96"))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor("#6b6f76"))
    return p


def make_light_palette():
    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, QColor("#f2f3f5"))
    p.setColor(QPalette.ColorRole.WindowText, QColor("#1f2328"))
    p.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
    p.setColor(QPalette.ColorRole.AlternateBase, QColor("#f2f3f5"))
    p.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
    p.setColor(QPalette.ColorRole.ToolTipText, QColor("#1f2328"))
    p.setColor(QPalette.ColorRole.Text, QColor("#1f2328"))
    p.setColor(QPalette.ColorRole.Button, QColor("#e6e8eb"))
    p.setColor(QPalette.ColorRole.ButtonText, QColor("#1f2328"))
    p.setColor(QPalette.ColorRole.BrightText, QColor("#d1242f"))
    p.setColor(QPalette.ColorRole.Link, QColor("#0b5fd0"))
    p.setColor(QPalette.ColorRole.Highlight, QColor("#2f6fe0"))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    p.setColor(QPalette.ColorRole.PlaceholderText, QColor("#7a808a"))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor("#9aa0a8"))
    return p


def system_is_dark():
    pal = _SYSTEM_PALETTE or QApplication.palette()
    return pal.color(QPalette.ColorRole.Window).lightness() < 128


def effective_dark() -> bool:
    """Az éppen alkalmazott téma sötét-e (az automatikus mód feloldva)."""
    return _EFFECTIVE_DARK


def apply_theme(app, key):
    """Téma alkalmazása: 'auto' | 'light' | 'dark'."""
    global _EFFECTIVE_DARK
    if key not in THEMES:
        key = "auto"
    effective = ("dark" if system_is_dark() else "light") if key == "auto" else key
    _EFFECTIVE_DARK = effective == "dark"

    app.setStyle(QStyleFactory.create("Fusion"))
    app.setPalette(make_dark_palette() if effective == "dark" else make_light_palette())

    qss_file = THEME_DIR / f"{effective}.qss"
    try:
        app.setStyleSheet(qss_file.read_text(encoding="utf-8"))
    except OSError as e:
        print(f"Figyelem: a témafájl nem olvasható ({qss_file}): {e}")
        app.setStyleSheet("")
