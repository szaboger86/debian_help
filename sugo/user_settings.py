"""Felhasználói beállítások: alap adatbázis helye, legutóbbi adatbázisok (QSettings)."""
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

MAX_RECENT = 8


def default_db_path() -> Path:
    """Az alapértelmezett adatbázis: ~/.local/share/debian-sugo/sugo.db"""
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    return Path(base) / "debian-sugo" / "sugo.db"


def _stored_list() -> list[str]:
    value = QSettings().value("db/recent", [])
    if isinstance(value, str):
        value = [value] if value else []
    return [str(v) for v in (value or [])]


def recent_databases() -> list[Path]:
    """A legutóbb használt adatbázisok (a már nem létezők kimaradnak), a legújabb elöl."""
    return [Path(p) for p in _stored_list() if Path(p).is_file()]


def add_recent(path) -> None:
    path = str(Path(path).resolve())
    items = [path] + [p for p in _stored_list() if p != path]
    QSettings().setValue("db/recent", items[:MAX_RECENT])


def clear_recent() -> None:
    QSettings().setValue("db/recent", [])


def last_database() -> Path | None:
    recent = recent_databases()
    return recent[0] if recent else None
