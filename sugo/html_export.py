"""Mentés: a szerkesztett dokumentum Qt-s HTML-ként (ugyanúgy, mint a Szoftver-Tervező Naplója)."""
import re

from pathlib import Path

from PySide6.QtGui import QBrush, QColor, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat
from PySide6.QtWidgets import QTextBrowser

_BODY_FONT = re.compile(r"font-family:'[^']*';\s*font-size:[\d.]+pt;\s*")


_HEADING = re.compile(r"(<h([1-6])\b[^>]*>)(.*?)(</h\2>)", re.S)
_SPAN = re.compile(r'<span style="([^"]*)">')


def _keep_heading_weights(html: str) -> str:
    """A Qt a címsor-címkét eleve félkövérnek veszi, ezért ha a szöveg normál vastagságú,
    nem ír ki font-weight-et, és visszatöltéskor újra félkövér lesz. Itt kiírjuk a 400-at."""
    def fix_heading(m):
        inner = _SPAN.sub(
            lambda sm: sm.group(0) if "font-weight" in sm.group(1)
            else f'<span style="{sm.group(1)} font-weight:400;">', m.group(3))
        if "<span" not in inner and inner.strip():
            inner = f'<span style=" font-weight:400;">{inner}</span>'
        return m.group(1) + inner + m.group(4)
    return _HEADING.sub(fix_heading, html)


def export_html(doc) -> str:
    """A dokumentum HTML-je. A <body>-ból kiveszi a gép betűtípusát/méretét, hogy az
    alkalmazás alapbetűje később is állítható maradjon (a kézzel állított méretek maradnak)."""
    html = _keep_heading_weights(doc.toHtml())
    return re.sub(r"(<body style=\")([^\"]*)(\")",
                  lambda m: m.group(1) + _BODY_FONT.sub("", m.group(2)) + m.group(3), html, count=1)


def new_page_html(title: str) -> str:
    """Üres oldal alapja: egy címsor."""
    doc = QTextDocument()
    doc.setMarkdown(f"# {title}\n")
    return export_html(doc)


_CODE_BG = QBrush(QColor(128, 128, 128, 48))   # átlátszó szürke: világos és sötét témán is jó


def _style_code_blocks(doc: QTextDocument) -> None:
    """A Markdown kódblokkok (```) fix szélességű betűt és háttérszínt kapnak (a Qt 5 ezt nem adja)."""
    mono = QTextCharFormat()
    mono.setFontFamilies(["Monospace"])
    mono.setFontFixedPitch(True)
    block = doc.begin()
    while block.isValid():
        if block.blockFormat().hasProperty(QTextFormat.Property.BlockCodeFence):
            cur = QTextCursor(block)
            bf = block.blockFormat()
            bf.setBackground(_CODE_BG)
            cur.setBlockFormat(bf)
            cur.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            cur.mergeCharFormat(mono)
        block = block.next()


def markdown_to_html(markdown: str, base_dir: Path | None = None) -> str:
    """Markdown -> a program saját (Qt-s) HTML-je."""
    view = QTextBrowser()
    if base_dir is not None:
        view.setSearchPaths([str(base_dir)])
    view.setMarkdown(markdown.replace("![](", "![kép]("))   # a Qt eldobja az üres alt-szövegű képeket
    _style_code_blocks(view.document())
    return export_html(view.document())
