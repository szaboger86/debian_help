"""Alkalmazás-szintű naplózás (a Szoftver-Tervező app_logging.py-jának mintájára, PySide6-re).

- naplófájl (rotálva, hogy ne nőjön a végtelenségig): ~/.local/share/debian-sugo/logs/debian-sugo.log
- élő Qt-jeles kezelő (QtLogHandler): az Alkalmazásnapló ablak ezen át látja azonnal az új sorokat
- futás közben állítható naplózási szint (DEBUG / INFO / WARNING / ERROR)
- kezeletlen kivételek naplózása (és a crash.log-ba írása), a Qt saját üzenetei is a naplóba kerülnek

Minden modul a `logging.getLogger(__name__)` hívással naplóz; a "sugo" logger alá tartoznak.
"""
from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, QtMsgType, Signal

LOGGER_NAME = "sugo"
LOG_FILE_NAME = "debian-sugo.log"
CRASH_FILE_NAME = "crash.log"
MAX_BYTES = 1_000_000
BACKUP_COUNT = 5

# a naplózási szintek: azonosító -> (logging szint, megjelenített név)
LEVELS = {
    "DEBUG": (logging.DEBUG, "Hibakeresés (DEBUG): minden részlet"),
    "INFO": (logging.INFO, "Információ (INFO): a fontos események"),
    "WARNING": (logging.WARNING, "Figyelmeztetés (WARNING): csak a gyanús dolgok"),
    "ERROR": (logging.ERROR, "Hiba (ERROR): csak a hibák"),
}
DEFAULT_LEVEL = "INFO"

FORMAT = "[%(asctime)s] %(levelname)s: %(message)s  (%(name)s)"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


class _SignalEmitter(QObject):
    """Csak a jel hordozója (külön a logging.Handler-től, hogy ne ütközzenek a metódusnevek)."""

    log_record = Signal(str, int)       # (formázott sor, szint)


class QtLogHandler(logging.Handler):
    """Minden naplósort Qt-jelként is kibocsát, hogy a naplóablak valós időben megjeleníthesse."""

    def __init__(self) -> None:
        super().__init__()
        self._emitter = _SignalEmitter()

    @property
    def log_record(self):
        return self._emitter.log_record

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._emitter.log_record.emit(self.format(record), record.levelno)
        except Exception:                      # naplózás közben nem dobhat hibát
            self.handleError(record)


# Egyetlen példány: a naplóablak erre csatlakozik, bárhányszor nyitja/zárja a felhasználó.
qt_log_handler = QtLogHandler()

_file_handler: logging.handlers.RotatingFileHandler | None = None
_console_handler: logging.Handler | None = None
_log_dir: Path | None = None
_original_excepthook = None


def level_value(name: str) -> int:
    return LEVELS.get(str(name).upper(), LEVELS[DEFAULT_LEVEL])[0]


def level_name(value: int) -> str:
    for name, (num, _label) in LEVELS.items():
        if num == value:
            return name
    return DEFAULT_LEVEL


def settings_file() -> Path:
    """A beállítások (QSettings) fájlja, pl. ~/.config/debian-sugo/debian-sugo.conf."""
    return Path(QSettings().fileName())


def settings_writable() -> bool:
    """Írható-e a beállítások fájlja (vagy ha még nincs, a mappája létrehozható/írható)."""
    path = settings_file()
    if path.exists():
        return os.access(path, os.W_OK)
    parent = path.parent
    while not parent.exists() and parent != parent.parent:
        parent = parent.parent
    return os.access(parent, os.W_OK)


def default_log_dir() -> Path:
    from .user_settings import default_db_path
    return default_db_path().parent / "logs"


def log_dir() -> Path:
    return _log_dir if _log_dir is not None else default_log_dir()


def log_file() -> Path:
    return log_dir() / LOG_FILE_NAME


def crash_file() -> Path:
    return log_dir() / CRASH_FILE_NAME


def setup_logging(level: str = DEFAULT_LEVEL, directory: Path | None = None,
                  console: bool | None = None) -> Path:
    """Induláskor egyszer hívandó (újrahívható: a régi kezelőket lecseréli). A naplófájl útvonalát adja.
    console=None: csak akkor ír a konzolra is, ha a program terminálból fut."""
    global _file_handler, _console_handler, _log_dir
    shutdown_logging()
    _log_dir = Path(directory) if directory is not None else default_log_dir()
    _log_dir.mkdir(parents=True, exist_ok=True)
    value = level_value(level)

    formatter = logging.Formatter(FORMAT, DATE_FORMAT)
    _file_handler = logging.handlers.RotatingFileHandler(
        log_file(), maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    _file_handler.setFormatter(formatter)
    _file_handler.setLevel(value)
    qt_log_handler.setFormatter(formatter)
    qt_log_handler.setLevel(value)

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG)               # a tényleges szűrés a kezelőkön történik
    logger.propagate = False
    logger.addHandler(_file_handler)
    logger.addHandler(qt_log_handler)

    if console is None:
        console = bool(getattr(sys.stderr, "isatty", lambda: False)())
    if console:
        _console_handler = logging.StreamHandler()
        _console_handler.setFormatter(formatter)
        _console_handler.setLevel(value)
        logger.addHandler(_console_handler)
    return log_file()


def shutdown_logging() -> None:
    """A kezelők eltávolítása és a fájl lezárása (kilépéskor és újrakonfiguráláskor)."""
    global _file_handler, _console_handler
    logger = logging.getLogger(LOGGER_NAME)
    for handler in (_file_handler, qt_log_handler, _console_handler):
        if handler is not None:
            logger.removeHandler(handler)
    if _file_handler is not None:
        _file_handler.close()
    _file_handler = None
    _console_handler = None


def set_log_level(level: str | int) -> None:
    """Futás közben állítja a minimum szintet: ettől kezdve ez kerül a fájlba és az ablakba is."""
    value = level if isinstance(level, int) else level_value(level)
    for handler in (_file_handler, qt_log_handler, _console_handler):
        if handler is not None:
            handler.setLevel(value)


def change_level(level: str) -> None:
    """A naplózási szint állítása a felhasználótól: azonnal érvénybe lép, és megmarad (QSettings)."""
    from PySide6.QtCore import QSettings
    name = level if level in LEVELS else DEFAULT_LEVEL
    QSettings().setValue("log/level", name)
    set_log_level(name)
    logging.getLogger(LOGGER_NAME).info("Naplózási szint beállítva: %s", name)


def saved_level() -> str:
    from PySide6.QtCore import QSettings
    value = str(QSettings().value("log/level", DEFAULT_LEVEL))
    return value if value in LEVELS else DEFAULT_LEVEL


def current_level() -> str:
    handler = _file_handler or qt_log_handler
    return level_name(handler.level)


def read_log_text(max_bytes: int = 1_000_000) -> str:
    """A naplófájl vége (legfeljebb max_bytes bájt), hiányzó fájlnál üres szöveg."""
    path = log_file()
    if not path.exists():
        return ""
    with path.open("rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - max_bytes))
        data = f.read()
    text = data.decode("utf-8", errors="replace")
    if size > max_bytes:                          # a levágott első sor töredék lehet
        text = text.split("\n", 1)[-1]
    return text


def clear_log() -> None:
    """A naplófájl kiürítése (a kezelő tovább ír ugyanabba a fájlba)."""
    path = log_file()
    if _file_handler is not None and _file_handler.stream is not None:
        _file_handler.stream.seek(0)
        _file_handler.stream.truncate()
        _file_handler.flush()
    elif path.exists():
        path.write_text("", encoding="utf-8")


def log_header(text: str) -> None:
    """Időbélyeges, szint nélküli fejlécsor (pl. 'program indul'); a fájlba és az élő ablakba is."""
    line = f"[{datetime.now().strftime(DATE_FORMAT)}] {text}"
    if _file_handler is not None and _file_handler.stream is not None:
        _file_handler.stream.write(line + "\n")
        _file_handler.flush()
    qt_log_handler.log_record.emit(line, logging.INFO)


# ----------------------------------------------------------------------
# Kezeletlen kivételek, Qt üzenetek
# ----------------------------------------------------------------------
def install_excepthook() -> None:
    """A kezeletlen kivételek a naplóba (CRITICAL) és a crash.log-ba kerülnek. A PySide6 enélkül a
    slotokban fellépő kivételnél lezárná a programot."""
    global _original_excepthook
    if _original_excepthook is not None:
        return
    _original_excepthook = sys.excepthook

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        logging.getLogger(LOGGER_NAME).critical("Kezeletlen kivétel:\n%s", text.rstrip())
        try:
            with crash_file().open("a", encoding="utf-8") as f:
                f.write(f"[{datetime.now().strftime(DATE_FORMAT)}] Kezeletlen kivétel:\n{text}\n")
        except OSError:
            pass
        _original_excepthook(exc_type, exc, tb)

    sys.excepthook = hook


def uninstall_excepthook() -> None:
    global _original_excepthook
    if _original_excepthook is not None:
        sys.excepthook = _original_excepthook
        _original_excepthook = None


_QT_LEVELS = {
    QtMsgType.QtDebugMsg: logging.DEBUG,
    QtMsgType.QtInfoMsg: logging.INFO,
    QtMsgType.QtWarningMsg: logging.WARNING,
    QtMsgType.QtCriticalMsg: logging.ERROR,
    QtMsgType.QtFatalMsg: logging.CRITICAL,
}


def qt_message_handler(mode, context, message) -> None:
    """A Qt saját üzenetei a naplóba. Az ártalmatlan Wayland-figyelmeztetést elnyeli."""
    if "QWindow::requestActivate()" in message or "propagateSizeHints()" in message:
        return
    logging.getLogger(f"{LOGGER_NAME}.qt").log(_QT_LEVELS.get(mode, logging.WARNING), "%s", message)
