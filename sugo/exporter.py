"""Az adatbázis exportálása HTML-fájlokba (mappaszerkezet = menüfa). GUI-független."""
from __future__ import annotations

import logging

import mimetypes
import re
from pathlib import Path

from .store import Store, StoreError, parse_asset_url

_ASSET_REF = re.compile(r"sugo-asset:(?://)?(\d+)")
_BAD_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


log = logging.getLogger(__name__)

def safe_name(title: str) -> str:
    name = _BAD_CHARS.sub("_", title).strip().strip(".")
    return name or "nevtelen"


def _unique(name: str, used: set[str], suffix: str = "") -> str:
    candidate, n = name, 2
    while (candidate + suffix).casefold() in used:
        candidate = f"{name} ({n})"
        n += 1
    used.add((candidate + suffix).casefold())
    return candidate + suffix


def export_html_folder(store: Store, target) -> int:
    """Az oldalak .html fájlként, a mappák alkönyvtárként; a képek az assets/ mappába kerülnek.
    A cél mappa nem létezhet, vagy üres kell legyen. Az exportált oldalak számát adja vissza."""
    target = Path(target)
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise StoreError(f"A cél mappa nem üres: {target}")
    target.mkdir(parents=True, exist_ok=True)

    asset_files: dict[int, str] = {}
    asset_names: set[str] = set()
    pages = 0

    def asset_path(asset_id: int) -> str | None:
        if asset_id in asset_files:
            return asset_files[asset_id]
        try:
            asset = store.get_asset(asset_id)
        except StoreError:
            return None
        ext = Path(asset.name).suffix or mimetypes.guess_extension(asset.mime) or ""
        stem = safe_name(Path(asset.name).stem)
        filename = _unique(f"{asset_id}_{stem}", asset_names, ext)
        (target / "assets").mkdir(exist_ok=True)
        (target / "assets" / filename).write_bytes(asset.data)
        asset_files[asset_id] = f"assets/{filename}"
        return asset_files[asset_id]

    def export_level(parent_id, directory: Path, depth: int):
        nonlocal pages
        used: set[str] = set()
        directory.mkdir(exist_ok=True)
        for node in store.children(parent_id):
            if node.is_folder:
                sub = _unique(safe_name(node.title), used)
                export_level(node.id, directory / sub, depth + 1)
            else:
                html = store.page_html(node.id)

                def repl(m, depth=depth):
                    rel = asset_path(int(m.group(1)))
                    return ("../" * depth + rel) if rel else m.group(0)

                html = _ASSET_REF.sub(repl, html)
                filename = _unique(safe_name(node.title), used, ".html")
                (directory / filename).write_text(html, encoding="utf-8")
                pages += 1

    export_level(None, target, 0)
    log.info("HTML-exportálás kész: %d oldal, %d kép → %s", pages, len(asset_files), target)
    return pages


__all__ = ["export_html_folder", "safe_name", "parse_asset_url"]
