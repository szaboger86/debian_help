"""Betűméretek rendbetétele a szerkesztőben (GUI-független, a QTextDocument-et használja).

A Qt a HTML-címkékhez (<h1>…<h6>, <big>, <small>) és a `font-size: xx-large` / `16px` típusú CSS-hez
*relatív méretkorrekciót* (FontSizeAdjustment) vagy pixelméretet (FontPixelSize) tárol, és ezek
felülírják az explicit pontméretet. Emiatt egy címsor betűmérete nem volt állítható, és újratöltéskor
a címke újra beírta a korrekciót. Itt ezeket tényleges pontmérettel váltjuk ki: a kinézet nem változik,
de innentől a méret állítható, és mentés/újratöltés után is megmarad.
"""
from __future__ import annotations

from PySide6.QtGui import QTextCharFormat, QTextCursor, QTextDocument, QTextFormat

PROP = QTextFormat.Property
PX_PER_PT = 96 / 72                      # a HTML px/pt aránya


def _has_relative_or_pixel_size(fmt: QTextCharFormat) -> bool:
    """A Qt számára a relatív korrekció puszta MEGLÉTE is felülírja a pontméretet (az <h4> címke
    0 értékű korrekciót ír be, és ettől a 30 pt is az alapméret marad), ezért nem az értéket nézzük."""
    return (fmt.hasProperty(PROP.FontSizeAdjustment)
            or float(fmt.property(PROP.FontPixelSize) or 0) > 0)


def effective_point_size(fmt: QTextCharFormat, default: float = 0.0) -> float:
    """A formátum tényleges betűmérete pontban. Az explicit pontméret az erősebb; különben a
    pixelméretből, végül a relatív korrekcióból számolt (ahogy a Qt kirajzolja)."""
    if fmt.fontPointSize() > 0:
        return fmt.fontPointSize()
    px = float(fmt.property(PROP.FontPixelSize) or 0)
    if px > 0:
        return round(px / PX_PER_PT, 1)
    size = fmt.font().pointSizeF()
    return size if size > 0 else default


def _cleared(fmt: QTextCharFormat, point_size: float | None = None) -> QTextCharFormat:
    """A formátum másolata relatív/pixeles méret nélkül, explicit pontmérettel."""
    new = QTextCharFormat(fmt)
    size = point_size if point_size is not None else effective_point_size(fmt)
    new.clearProperty(PROP.FontPixelSize)
    new.clearProperty(PROP.FontSizeAdjustment)
    if size > 0:
        new.setFontPointSize(size)
    return new


def _fragments(doc: QTextDocument, start: int, end: int):
    """(pozíció, hossz, formátum) a [start, end) tartományt érintő szövegtöredékekre."""
    block = doc.findBlock(start)
    while block.isValid() and block.position() < end:
        it = block.begin()
        while not it.atEnd():
            frag = it.fragment()
            f_start, f_end = frag.position(), frag.position() + frag.length()
            if f_end > start and f_start < end:
                yield max(f_start, start), min(f_end, end) - max(f_start, start), frag.charFormat()
            it += 1
        block = block.next()


def normalize_font_sizes(doc: QTextDocument) -> int:
    """A dokumentum összes relatív/pixeles méretének cseréje explicit pontméretre. A módosított
    töredékek számát adja (a második hívás 0-t ad). Képeket nem érint."""
    work = [(pos, length, fmt) for pos, length, fmt in _fragments(doc, 0, doc.characterCount())
            if not fmt.isImageFormat() and _has_relative_or_pixel_size(fmt)]
    if not work:
        return 0
    edit = QTextCursor(doc)
    edit.beginEditBlock()
    for pos, length, fmt in work:
        cur = QTextCursor(doc)
        cur.setPosition(pos)
        cur.setPosition(pos + length, QTextCursor.MoveMode.KeepAnchor)
        cur.setCharFormat(_cleared(fmt))
    edit.endEditBlock()
    return len(work)


def clear_size_overrides(doc: QTextDocument, start: int, end: int) -> None:
    """A [start, end) tartományban eltávolítja a relatív/pixeles méretet (az explicit pontméretet
    megtartja). Pontméret-állítás után hívandó, hogy az új méret tényleg érvényesüljön."""
    work = [(pos, length, fmt) for pos, length, fmt in _fragments(doc, start, end)
            if not fmt.isImageFormat() and _has_relative_or_pixel_size(fmt)]
    for pos, length, fmt in work:
        cur = QTextCursor(doc)
        cur.setPosition(pos)
        cur.setPosition(pos + length, QTextCursor.MoveMode.KeepAnchor)
        keep = fmt.fontPointSize() if fmt.fontPointSize() > 0 else None
        cur.setCharFormat(_cleared(fmt, keep))


def clear_format_size_overrides(fmt: QTextCharFormat) -> QTextCharFormat:
    """Egy (blokk- vagy gépelési) formátum másolata relatív/pixeles méret nélkül."""
    keep = fmt.fontPointSize() if fmt.fontPointSize() > 0 else None
    return _cleared(fmt, keep) if _has_relative_or_pixel_size(fmt) else QTextCharFormat(fmt)
