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

from PyQt5.QtGui import QBrush, QColor, QTextCharFormat, QTextCursor, QTextFormat  # noqa: E402
from PyQt5.QtWidgets import QApplication, QTextBrowser  # noqa: E402

from sugo.config import SOURCES_DIR  # noqa: E402
from sugo.html_export import export_html  # noqa: E402
from sugo.theme import apply_theme  # noqa: E402

app = QApplication([])
apply_theme(app, "light")           # az alkalmazás betűmérete (QSS) érvényesüljön a címsor-méretekben

CODE_BG = QBrush(QColor(128, 128, 128, 48))     # átlátszó szürke: világos és sötét témán is jó
mono = QTextCharFormat()
mono.setFontFamily("Monospace")
mono.setFontFixedPitch(True)


def style_code_blocks(doc):
    block = doc.begin()
    while block.isValid():
        if block.blockFormat().hasProperty(QTextFormat.BlockCodeFence):
            cur = QTextCursor(block)
            bf = block.blockFormat()
            bf.setBackground(CODE_BG)
            cur.setBlockFormat(bf)
            cur.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
            cur.mergeCharFormat(mono)
        block = block.next()


archive = ROOT / "archive_md"
for md in sorted(SOURCES_DIR.rglob("*.md")):
    target = md.with_suffix(".html")
    if target.exists():
        print("KIHAGYVA (van már .html):", md.relative_to(ROOT))
        continue
    edit = QTextBrowser()
    edit.setSearchPaths([str(md.parent)])
    text = md.read_text(encoding="utf-8")
    text = text.replace("![](", "![kép](")     # a Qt eldobja az üres alt-szövegű képeket
    edit.setMarkdown(text)
    style_code_blocks(edit.document())
    target.write_text(export_html(edit.document()), encoding="utf-8")
    dest = archive / md.relative_to(SOURCES_DIR)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(md), str(dest))
    print(f"{md.relative_to(ROOT)}  ->  {target.name}  ({target.stat().st_size} B)")
