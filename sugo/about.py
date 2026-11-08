"""A Névjegy ablak szövege (GUI-független, tesztelhető)."""
from __future__ import annotations

import sys
from html import escape

from PyQt5.QtCore import PYQT_VERSION_STR, QT_VERSION_STR

from .build_info import build_info
from .config import APP_NAME, APP_VERSION
from .store import SCHEMA_VERSION


def about_html(info: dict | None = None) -> str:
    """A Névjegy HTML-je. A verzió a version_info.py-ból jön; a csatorna (dev/preview) csak akkor
    látszik, ha nem stabil kiadás; a git adatok (ág, commit, dátum) csak ha elérhetők."""
    info = info or build_info()
    version = f"<b>{escape(str(info.get('version', APP_VERSION)))}</b>"
    if info.get("channel") and info["channel"] != "stable":
        version += f" ({escape(info['channel'])})"
    parts = [f"<h3>{escape(APP_NAME)}</h3>", f"<p>Verzió: {version}</p>"]
    build = [x for x in (info.get("commit"), info.get("date")) if x]
    if build:
        branch = f", ág: {escape(info['branch'])}" if info.get("branch") else ""
        parts.append(f"<p>Build: {escape(' · '.join(build))}{branch}</p>")
    parts += [
        "<p>Magyar nyelvű Debian / Linux súgó és tudásbázis.</p>",
        f"<p>Python {sys.version.split()[0]} · Qt {QT_VERSION_STR} · PyQt {PYQT_VERSION_STR}"
        f" · adatbázis-séma v{SCHEMA_VERSION}</p>",
        "<p>Készítette: Szabó Gergely</p>",
    ]
    return "".join(parts)
