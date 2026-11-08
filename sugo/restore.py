"""Eredeti HTML oldalak visszaállítása az adatbázisba (GUI-független).

Az oldal tartalma új mentésként kerül be, így a régi állapot az előzményekben megmarad
(Oldal menü → Korábbi állapotok…), és bármikor visszavehető.
"""
from __future__ import annotations

import logging

from dataclasses import dataclass, field
from pathlib import Path

from .importer import load_page_html
from .store import Node, Store, html_to_text


log = logging.getLogger(__name__)


@dataclass
class RestoreResult:
    restored: list[str] = field(default_factory=list)       # új tartalmat kapott
    unchanged: list[str] = field(default_factory=list)      # már megegyezett az eredetivel
    no_original: list[str] = field(default_factory=list)    # nincs hozzá eredeti fájl
    no_page: list[str] = field(default_factory=list)        # az adatbázisban nincs megfelelő oldal
    assets: int = 0


def _leaves(tree: dict, prefix: tuple = ()):
    for title, value in tree.items():
        if isinstance(value, dict):
            yield from _leaves(value, prefix + (title,))
        else:
            yield prefix + (title,), Path(value)


def _find_by_titles(store: Store, titles: tuple) -> Node | None:
    parent = None
    node = None
    for title in titles:
        node = next((n for n in store.children(parent) if n.title == title), None)
        if node is None:
            return None
        parent = node.id
    return node if node is not None and not node.is_folder else None


def _text_index(store: Store) -> dict[str, list[int]]:
    index: dict[str, list[int]] = {}
    for _depth, node in store.walk():
        if not node.is_folder:
            index.setdefault(html_to_text(store.page_html(node.id)), []).append(node.id)
    return index


def restore_original_pages(store: Store, tree: dict, originals_dir, sources_dir, *,
                           dry_run: bool = False, only: set[str] | None = None) -> RestoreResult:
    """Minden olyan menüpont tartalmát az eredeti HTML fájlra cseréli, amihez az `originals_dir`
    alatt (a `sources_dir`-hez viszonyított azonos útvonalon) van nem üres fájl.

    Az oldal megkeresése: a menüfa címei szerint; ha ez nem sikerül, vagy az eredeti nem szerepel a
    menüfában (pl. a "Besorolatlan" mappa oldalai), akkor a `sources_dir`-ben lévő jelenlegi fájl
    szövege alapján. `only`: csak ezek a menüpont-címek. `dry_run`: csak jelent, nem ír."""
    originals_dir, sources_dir = Path(originals_dir), Path(sources_dir)
    result = RestoreResult()
    text_index: dict[str, list[int]] | None = None
    handled: set[Path] = set()

    def locate(rel: Path, titles: tuple | None) -> Node | None:
        nonlocal text_index
        node = _find_by_titles(store, titles) if titles else None
        if node is None:                                   # tartalom-egyezés: a jelenlegi (átalakított),
            if text_index is None:                         # vagy az eredeti fájl szövegével (újrafuttatáskor)
                text_index = _text_index(store)
            for candidate in (sources_dir / rel, originals_dir / rel):
                if candidate.is_file() and candidate.stat().st_size > 0:
                    ids = text_index.get(html_to_text(candidate.read_text(encoding="utf-8")), [])
                    # az eredeti szövegével több oldal is egyezhet (azonos tartalmú duplikátumok,
                    # amik már vissza lettek állítva): ilyenkor mindegyik "már az eredeti"
                    if len(ids) == 1 or (ids and candidate.parent == (originals_dir / rel).parent
                                         and candidate == originals_dir / rel):
                        return store.get_node(ids[0])
        return node

    def process(label: str, rel: Path, titles: tuple | None) -> None:
        original = originals_dir / rel
        handled.add(rel)
        if not original.is_file() or original.stat().st_size == 0:
            result.no_original.append(label)
            return
        node = locate(rel, titles)
        if node is None:
            result.no_page.append(label)
            return
        with store.transaction():
            html, res = load_page_html(store, original, originals_dir, extra_roots=[sources_dir])
            if html is None:
                result.no_original.append(label)
                return
            if html == store.page_html(node.id):
                result.unchanged.append(label)
                return
            if not dry_run:
                store.save_page(node.id, html)
                result.assets += res.assets
                log.info("Eredeti oldal visszaállítva: %s", label)
            result.restored.append(label)

    for titles, path in _leaves(tree):
        label = titles[-1]
        if only is not None and label not in only:
            continue
        process(label, path.relative_to(sources_dir), titles)

    if only is None:                                       # a fában nem szereplő eredetik
        for original in sorted(originals_dir.rglob("*.html")):
            rel = original.relative_to(originals_dir)
            if rel not in handled and original.stat().st_size > 0:
                process(str(rel), rel, None)
    return result
