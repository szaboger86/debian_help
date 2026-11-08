"""Tartalom importálása az adatbázisba fájlokból (GUI-független).

Két mód:
  * import_content_tree(): a program menüfája (content.py) szerint - a hiányzó oldalak helyén
    üres, címsoros oldal jön létre, a fában nem szereplő fájlok a "Besorolatlan" mappába kerülnek;
  * import_folder(): egy tetszőleges mappa (alkönyvtárak = mappák, .html/.md fájlok = oldalak).

A képek (<img src="fájl.png">) az adatbázisba kerülnek (assets), a hivatkozás
sugo-asset://<id> lesz. Csak az importált gyökérmappán belüli fájlokat olvassa be.
"""
from __future__ import annotations

import mimetypes
import re
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Callable

from .store import Store, asset_url, html_to_text

PAGE_SUFFIXES = {".html", ".htm", ".md"}
_IMG_SRC = re.compile(r"""(<img\b[^>]*?\bsrc=)(["'])([^"']+)\2""", re.I)
_H1 = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.I | re.S)
_URL_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)

MdToHtml = Callable[[str, Path], str]       # (markdown szöveg, mappa a képekhez) -> HTML


@dataclass
class ImportResult:
    folders: int = 0
    pages: int = 0
    assets: int = 0
    placeholders: list[str] = field(default_factory=list)     # hiányzó fájl helyén létrehozott üres oldalak
    unplaced: list[str] = field(default_factory=list)         # a fában nem szereplő, de importált fájlok
    missing_assets: list[str] = field(default_factory=list)   # nem található képek
    skipped: list[str] = field(default_factory=list)          # nem importálható fájlok (indok-szöveggel)

    def merge(self, other: "ImportResult") -> None:
        self.folders += other.folders
        self.pages += other.pages
        self.assets += other.assets
        self.placeholders += other.placeholders
        self.unplaced += other.unplaced
        self.missing_assets += other.missing_assets
        self.skipped += other.skipped


def placeholder_html(title: str) -> str:
    return f"<h1>{escape(title)}</h1>"


def humanize(stem: str) -> str:
    text = re.sub(r"[_\-]+", " ", stem).strip()
    return (text[:1].upper() + text[1:]) if text else stem


def guess_title(html: str, fallback_stem: str) -> str:
    """A lap első <h1> címe, különben a fájlnévből képzett cím."""
    m = _H1.search(html)
    if m:
        title = html_to_text(m.group(1)).replace("\n", " ").strip()
        if title:
            return title
    return humanize(fallback_stem)


def _inline_assets(store: Store, html: str, page_dir: Path, root: Path,
                   result: ImportResult) -> str:
    """A helyi képeket az adatbázisba teszi, és sugo-asset:// hivatkozásra cseréli."""
    root = root.resolve()

    def repl(m: re.Match) -> str:
        prefix, quote, src = m.group(1), m.group(2), m.group(3)
        if _URL_SCHEME.match(src) or src.startswith("//"):        # http:, data:, sugo-asset: ...
            return m.group(0)
        candidate = (page_dir / src).resolve() if not Path(src).is_absolute() else Path(src).resolve()
        if not (candidate.is_file() and candidate.is_relative_to(root)):
            result.missing_assets.append(f"{page_dir / src}")
            return m.group(0)
        mime = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        asset_id, created = store.add_asset_ex(candidate.name, mime, candidate.read_bytes())
        result.assets += int(created)
        return f"{prefix}{quote}{asset_url(asset_id)}{quote}"

    return _IMG_SRC.sub(repl, html)


def _read_page_html(store: Store, path: Path, root: Path, result: ImportResult,
                    md_to_html: MdToHtml | None) -> str | None:
    """Egy fájl HTML-je (képekkel együtt), vagy None, ha nem importálható."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".md":
        if md_to_html is None:
            result.skipped.append(f"{path} (Markdown, nincs átalakító)")
            return None
        text = md_to_html(text, path.parent)
    return _inline_assets(store, text, path.parent, root, result)


# ----------------------------------------------------------------------
# Tetszőleges mappa
# ----------------------------------------------------------------------
def import_folder(store: Store, folder, parent_id: int | None = None, *,
                  md_to_html: MdToHtml | None = None, _root: Path | None = None) -> ImportResult:
    """A mappa tartalma: alkönyvtár -> mappa, .html/.md fájl -> oldal. Üres mappák kimaradnak."""
    folder = Path(folder)
    root = _root or folder
    result = ImportResult()
    entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))
    with store.transaction():
        for entry in entries:
            if entry.name.startswith("."):
                continue
            if entry.is_dir():
                # Az almappát csak akkor hozzuk létre, ha lesz benne oldal.
                if not _has_pages(entry):
                    continue
                folder_id = store.add_folder(parent_id, humanize(entry.name))
                result.folders += 1
                result.merge(import_folder(store, entry, folder_id,
                                           md_to_html=md_to_html, _root=root))
            elif entry.suffix.lower() in PAGE_SUFFIXES:
                if entry.stat().st_size == 0:
                    result.skipped.append(f"{entry} (üres fájl)")
                    continue
                html = _read_page_html(store, entry, root, result, md_to_html)
                if html is None:
                    continue
                store.add_page(parent_id, guess_title(html, entry.stem), html)
                result.pages += 1
    return result


def _has_pages(folder: Path) -> bool:
    return any(p.is_file() and p.suffix.lower() in PAGE_SUFFIXES and not p.name.startswith(".")
               for p in folder.rglob("*"))


# ----------------------------------------------------------------------
# A program menüfája (content.py) szerint
# ----------------------------------------------------------------------
def _tree_leaves(tree: dict) -> list[Path]:
    out: list[Path] = []
    for value in tree.values():
        out.extend(_tree_leaves(value) if isinstance(value, dict) else [value])
    return out


def import_content_tree(store: Store, tree: dict, sources_dir, parent_id: int | None = None, *,
                        md_to_html: MdToHtml | None = None,
                        unplaced_folder: str | None = "Besorolatlan") -> ImportResult:
    """A menüfa szerkezetét és címeit megtartva importál. Hiányzó (vagy üres) fájl helyén
    címsoros üres oldal jön létre; a fában nem szereplő fájlok az `unplaced_folder` mappába kerülnek."""
    sources_dir = Path(sources_dir)
    result = ImportResult()
    with store.transaction():
        _import_tree_level(store, tree, sources_dir, parent_id, md_to_html, result)
        if unplaced_folder:
            referenced = {p.resolve() for p in _tree_leaves(tree)}
            extra = [p for p in sorted(sources_dir.rglob("*"), key=lambda p: str(p).casefold())
                     if p.is_file() and p.suffix.lower() in PAGE_SUFFIXES
                     and p.resolve() not in referenced and not p.name.startswith(".")
                     and p.stat().st_size > 0]
            if extra:
                folder_id = store.add_folder(parent_id, unplaced_folder)
                result.folders += 1
                for path in extra:
                    html = _read_page_html(store, path, sources_dir, result, md_to_html)
                    if html is None:
                        continue
                    store.add_page(folder_id, guess_title(html, path.stem), html)
                    result.pages += 1
                    result.unplaced.append(str(path.relative_to(sources_dir)))
    return result


def _import_tree_level(store, tree, sources_dir, parent_id, md_to_html, result):
    for title, value in tree.items():
        if isinstance(value, dict):
            folder_id = store.add_folder(parent_id, title)
            result.folders += 1
            _import_tree_level(store, value, sources_dir, folder_id, md_to_html, result)
            continue
        path = Path(value)
        html = None
        if path.is_file() and path.stat().st_size > 0:
            html = _read_page_html(store, path, sources_dir, result, md_to_html)
        if html is None:
            html = placeholder_html(title)
            result.placeholders.append(title)
        store.add_page(parent_id, title, html)
        result.pages += 1
