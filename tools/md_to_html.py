"""Egyszeri átalakítás: sources/**/*.md -> Qt-s HTML (a program saját formátuma).

Az eredeti .md fájlok az archive_md/ mappába kerülnek (ugyanazzal a mappaszerkezettel).
Használat (a projekt gyökeréből):  .venv/bin/python tools/md_to_html.py
"""
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from sugo.config import SOURCES_DIR  # noqa: E402
from sugo.html_export import markdown_to_html  # noqa: E402
from sugo.theme import apply_theme  # noqa: E402

app = QApplication([])
apply_theme(app, "light")           # az alkalmazás betűmérete (QSS) érvényesüljön a címsor-méretekben

archive = ROOT / "archive_md"
for md in sorted(SOURCES_DIR.rglob("*.md")):
    target = md.with_suffix(".html")
    if target.exists():
        print("KIHAGYVA (van már .html):", md.relative_to(ROOT))
        continue
    target.write_text(markdown_to_html(md.read_text(encoding="utf-8"), md.parent), encoding="utf-8")
    dest = archive / md.relative_to(SOURCES_DIR)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(md), str(dest))
    print(f"{md.relative_to(ROOT)}  ->  {target.name}  ({target.stat().st_size} B)")
