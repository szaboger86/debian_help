"""A műveletek ikonjai: a rendszer ikontémája, Qt beépített ikonokkal tartaléknak.

Nincs saját ikonkészlet. Minden művelethez szabványos (freedesktop) ikonnevek listája tartozik: a sima
név (pl. Breeze: `document-save`) és a `-symbolic` változat (pl. a modern GTK/Adwaita téma ezt hozza),
így KDE- és GTK-témákkal is működik. Ha a témában egyik név sincs meg, a Qt beépített ikonja
(QStyle.StandardPixmap) kerül a gombra, tehát ikon nélkül sosem marad egy művelet.

A venv-ben futó PySide6 saját Qt-ja nem tölti be a rendszer platformtémáját (KDE/GNOME), ezért
`setup_icon_theme()` felveszi a szabványos ikonmappákat, és a KDE/GTK beállításokból kideríti a témát.
Sötét témánál az ikonok világosra színeződnek (a legtöbb ikontéma sötét vonalas ikont ad).
"""
from __future__ import annotations

import logging
import os
import subprocess
from configparser import ConfigParser, Error as ConfigError
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QStyle

log = logging.getLogger(__name__)

SP = QStyle.StandardPixmap
ICON_SIZES = (16, 20, 24, 32, 48)
DARK_ICON_COLOR = "#dfe1e5"
FALLBACK_THEMES = ("breeze", "Adwaita", "hicolor")

# művelet (a főablak attribútuma) -> (ikonnév-jelöltek sorrendben, Qt tartalék-ikon)
ACTION_ICONS: dict[str, tuple[tuple[str, ...], QStyle.StandardPixmap]] = {
    "action_home": (("go-home", "go-home-symbolic"), SP.SP_DirHomeIcon),
    "action_new_page": (("document-new", "document-new-symbolic"), SP.SP_FileIcon),
    "action_new_folder": (("folder-new", "folder-new-symbolic"), SP.SP_FileDialogNewFolder),
    "action_rename": (("edit-rename", "edit-rename-symbolic", "document-edit-symbolic"),
                      SP.SP_FileDialogDetailedView),
    "action_delete": (("edit-delete", "edit-delete-symbolic", "user-trash"), SP.SP_TrashIcon),
    "action_edit": (("document-edit", "document-edit-symbolic", "accessories-text-editor"),
                    SP.SP_FileDialogContentsView),
    "action_save": (("document-save", "document-save-symbolic"), SP.SP_DialogSaveButton),
    "action_done": (("dialog-ok-apply", "dialog-ok-apply-symbolic", "object-select-symbolic"),
                    SP.SP_DialogApplyButton),
    "action_cancel": (("dialog-cancel", "dialog-cancel-symbolic", "process-stop-symbolic", "edit-undo"),
                      SP.SP_DialogCancelButton),
    "action_history": (("view-history", "view-history-symbolic", "document-open-recent",
                        "document-open-recent-symbolic"), SP.SP_BrowserReload),
    "action_replace": (("document-import", "document-import-symbolic", "go-down-symbolic"), SP.SP_ArrowDown),
    "action_trash": (("user-trash", "user-trash-symbolic"), SP.SP_TrashIcon),
    "action_new_db": (("document-new", "document-new-symbolic"), SP.SP_FileIcon),
    "action_open_db": (("document-open", "document-open-symbolic"), SP.SP_DialogOpenButton),
    "action_save_as": (("document-save-as", "document-save-as-symbolic", "document-save"), SP.SP_DialogSaveButton),
    "action_import": (("document-import", "document-import-symbolic", "go-down-symbolic"), SP.SP_ArrowDown),
    "action_export": (("document-export", "document-export-symbolic", "go-up-symbolic"), SP.SP_ArrowUp),
    "action_clear_db": (("edit-clear-all", "edit-clear-all-symbolic", "edit-delete-symbolic"),
                        SP.SP_DialogResetButton),
    "action_settings": (("preferences-system", "preferences-system-symbolic"), SP.SP_FileDialogInfoView),
    "action_quit": (("application-exit", "application-exit-symbolic", "window-close"), SP.SP_DialogCloseButton),
    "action_mode_ribbon": (("view-grid", "view-grid-symbolic", "view-app-grid-symbolic"),
                           SP.SP_FileDialogDetailedView),
    "action_mode_menubar": (("view-list-text", "view-list-symbolic", "view-list-details"),
                            SP.SP_FileDialogListView),
    "action_help": (("help-contents", "help-contents-symbolic", "help-browser"), SP.SP_DialogHelpButton),
    "action_db_info": (("dialog-information", "dialog-information-symbolic"), SP.SP_MessageBoxInformation),
    "action_log": (("text-x-log", "text-x-generic", "text-x-generic-symbolic"), SP.SP_FileDialogContentsView),
    "action_about": (("help-about", "help-about-symbolic", "dialog-information"), SP.SP_MessageBoxInformation),
}

# a témafa és a Kuka ikonjai
TREE_ICONS: dict[str, tuple[tuple[str, ...], QStyle.StandardPixmap]] = {
    "folder": (("folder", "folder-symbolic"), SP.SP_DirIcon),
    "page": (("text-x-generic", "text-x-generic-symbolic"), SP.SP_FileIcon),
}


# ----------------------------------------------------------------------
# Ikontéma felismerése és beállítása
# ----------------------------------------------------------------------
def icon_search_paths(env: dict | None = None, home: Path | None = None) -> list[str]:
    """A szabványos ikonmappák (XDG): ~/.local/share/icons, ~/.icons, XDG_DATA_DIRS/icons.
    Csak a létező mappák, ismétlődés nélkül, a Qt beépített :/icons útvonala a végén."""
    env = os.environ if env is None else env
    home = Path(home) if home is not None else Path.home()
    data_home = Path(env.get("XDG_DATA_HOME") or home / ".local" / "share")
    data_dirs = [Path(p) for p in (env.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if p]
    candidates = [data_home / "icons", home / ".icons", *[d / "icons" for d in data_dirs]]
    out: list[str] = []
    for path in candidates:
        if path.is_dir() and str(path) not in out:
            out.append(str(path))
    out.append(":/icons")
    return out


def _theme_exists(name: str, search_paths: list[str]) -> bool:
    return bool(name) and any((Path(p) / name / "index.theme").is_file() for p in search_paths if not p.startswith(":"))


def _ini_value(path: Path, section: str, key: str) -> str | None:
    parser = ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str                                   # a kulcsok kis/nagybetű-érzékenyek maradnak
    try:
        parser.read(path, encoding="utf-8")
        value = parser.get(section, key, fallback=None)
    except (OSError, ConfigError, UnicodeDecodeError):
        return None
    return value.strip().strip("'\"") if value and value.strip() else None


def detect_theme_name(search_paths: list[str], env: dict | None = None, home: Path | None = None,
                      runner=subprocess.run) -> str | None:
    """Az asztal ikontémája: KDE (kdeglobals), GTK (settings.ini), GNOME (gsettings); végül az első
    telepített a FALLBACK_THEMES-ből. Csak olyan téma jó, ami ténylegesen telepítve van."""
    env = os.environ if env is None else env
    home = Path(home) if home is not None else Path.home()
    config_home = Path(env.get("XDG_CONFIG_HOME") or home / ".config")
    desktop = (env.get("XDG_CURRENT_DESKTOP") or "").upper()

    kde = lambda: _ini_value(config_home / "kdeglobals", "Icons", "Theme")  # noqa: E731
    gtk3 = lambda: _ini_value(config_home / "gtk-3.0" / "settings.ini", "Settings", "gtk-icon-theme-name")  # noqa: E731
    gtk4 = lambda: _ini_value(config_home / "gtk-4.0" / "settings.ini", "Settings", "gtk-icon-theme-name")  # noqa: E731

    def gsettings() -> str | None:
        try:
            result = runner(["gsettings", "get", "org.gnome.desktop.interface", "icon-theme"],
                            capture_output=True, text=True, timeout=1, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
        out = (result.stdout or "").strip().strip("'\"")
        return out if result.returncode == 0 and out else None

    # KDE-n a kdeglobals az elsődleges, GNOME/GTK alatt a GTK-beállítás és a gsettings
    sources = [kde, gtk3, gtk4, gsettings] if "KDE" in desktop else [gtk3, gtk4, gsettings, kde]

    for source in sources:
        name = source()
        if name and _theme_exists(name, search_paths):
            return name
    for name in FALLBACK_THEMES:
        if _theme_exists(name, search_paths):
            return name
    return None


def setup_icon_theme(env: dict | None = None, home: Path | None = None) -> str | None:
    """Ikonkeresési útvonalak és téma beállítása (induláskor, a QApplication létrehozása után).
    A kiválasztott téma nevét adja vissza (None: nincs telepített téma, ilyenkor a Qt-tartalék dolgozik)."""
    paths = icon_search_paths(env, home)
    QIcon.setThemeSearchPaths(paths)
    name = detect_theme_name(paths, env, home)
    if name:
        QIcon.setThemeName(name)
    QIcon.setFallbackThemeName("hicolor")
    log.info("Ikontéma: %s (%d keresési útvonal)", name or "nincs telepített téma, Qt beépített ikonok", len(paths))
    return name


# ----------------------------------------------------------------------
# Ikonok
# ----------------------------------------------------------------------
def pick_icon(candidates: tuple[str, ...], fallback: QStyle.StandardPixmap, style: QStyle | None = None) -> QIcon:
    """Az első létező témaikon a jelöltek közül; különben a Qt beépített ikonja. Sosem null."""
    for name in candidates:
        if QIcon.hasThemeIcon(name):
            return QIcon.fromTheme(name)
    style = style or QApplication.style()
    return style.standardIcon(fallback)


def tint_icon(icon: QIcon, color: QColor | str, sizes: tuple[int, ...] = ICON_SIZES) -> QIcon:
    """Egyszínűre festett másolat (az átlátszóság megmarad). Normál és Aktív módban rajzol, a Letiltott
    megjelenést a Qt a Normálból maga képezi."""
    color = QColor(color)
    out = QIcon()
    for size in sizes:
        for mode in (QIcon.Mode.Normal, QIcon.Mode.Active):
            pm = icon.pixmap(QSize(size, size), mode)
            if pm.isNull():
                continue
            tinted = QPixmap(pm.size())
            tinted.setDevicePixelRatio(pm.devicePixelRatio())
            tinted.fill(Qt.GlobalColor.transparent)
            painter = QPainter(tinted)
            painter.drawPixmap(0, 0, pm)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            painter.fillRect(tinted.rect(), color)
            painter.end()
            out.addPixmap(tinted, mode)
    return out if not out.isNull() else icon


def action_icon(name: str, dark: bool, style: QStyle | None = None) -> QIcon:
    """Az ACTION_ICONS-beli művelet ikonja (sötét témában világosra színezve)."""
    candidates, fallback = ACTION_ICONS[name]
    icon = pick_icon(candidates, fallback, style)
    return tint_icon(icon, DARK_ICON_COLOR) if dark else icon


def apply_action_icons(window, dark: bool) -> int:
    """Az ablak műveleteire rárakja az ikonokat (menü, eszköztár és szalag ugyanazt a QAction-t használja).
    Témaváltáskor újra hívandó. A beállított ikonok számát adja vissza."""
    style = window.style() if hasattr(window, "style") else None
    count = 0
    for attr in ACTION_ICONS:
        action = getattr(window, attr, None)
        if isinstance(action, QAction):
            action.setIcon(action_icon(attr, dark, style))
            count += 1
    return count


def tree_icon(is_folder: bool, dark: bool, style: QStyle | None = None) -> QIcon:
    """A témafa mappa-/oldalikonja. A Qt a standard ikonjait is a rendszertémából veszi, ami sötét témán
    sötéten maradna, ezért itt is színezünk."""
    candidates, fallback = TREE_ICONS["folder" if is_folder else "page"]
    icon = pick_icon(candidates, fallback, style)
    return tint_icon(icon, DARK_ICON_COLOR) if dark else icon
