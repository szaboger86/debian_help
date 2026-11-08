"""Formázó eszköztár a helyben szerkesztéshez.

A Szoftver-Tervező Napló-fülének `build_richtext_toolbar` függvényéből átvéve
(Qt6-ra igazítva), kibővítve címsor- és listagombokkal.
"""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import (
    QAction, QBrush, QColor, QFont, QIcon, QPainter, QPalette, QPixmap, QTextBlockFormat,
    QTextCharFormat, QTextCursor, QTextFormat, QTextListFormat,
)
from PySide6.QtWidgets import (
    QApplication, QColorDialog, QComboBox, QLabel, QDoubleSpinBox, QMenu, QTextEdit, QToolBar,
    QToolButton, QVBoxLayout, QWidget,
)

from .text_sizes import (
    clear_format_size_overrides, clear_size_overrides, effective_point_size,
)

HEADING_NAMES = ["Normál szöveg", "Cím 1", "Cím 2", "Cím 3"]
# Előre definiált címsor-stílusok: betűméret pontban (a címsor félkövér). Utólag a méret szabadon állítható.
HEADING_STYLES = {1: 20.0, 2: 16.0, 3: 13.0}


def _align_icon(alignment, size=22):
    """Háromsoros igazítás-ikon, a téma betűszínével."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setPen(QApplication.palette().color(QPalette.ColorRole.ButtonText))
    for i, w in enumerate((16, 10, 14)):
        y = 5 + i * 5
        if alignment == Qt.AlignmentFlag.AlignLeft:
            x = 3
        elif alignment == Qt.AlignmentFlag.AlignRight:
            x = size - 3 - w
        else:
            x = (size - w) // 2
        painter.drawLine(x, y, x + w - 1, y)
        painter.drawLine(x, y + 1, x + w - 1, y + 1)
    painter.end()
    return QIcon(pixmap)


def _text_icon(letter, *, bold=False, italic=False, underline=False, size=22):
    """Egyszerű betű-ikon (B / I / U) a témának megfelelő színnel."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = painter.font()
    font.setPointSize(int(size * 0.7))
    font.setBold(bold)
    font.setItalic(italic)
    font.setUnderline(underline)
    painter.setFont(font)
    painter.setPen(QApplication.palette().color(QPalette.ColorRole.ButtonText))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, letter)
    painter.end()
    return QIcon(pixmap)


def _color_swatch_icon(color, size=20):
    """Kis, kerekített négyzet: az aktuális kiemelés-/betűszínt mutatja."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(color)
    painter.setPen(QColor("#888888"))
    painter.drawRoundedRect(1, 1, size - 2, size - 2, 3, 3)
    painter.end()
    return QIcon(pixmap)


class RichTextToolbar(QToolBar):
    """Formázó eszköztár egy QTextEdit-hez (vagy QTextBrowser-hez)."""

    image_requested = Signal()      # a Kép gombra kattintottak (a beszúrást a nézet végzi)

    def __init__(self, target: QTextEdit, parent=None):
        super().__init__(parent)
        self.target = target
        self._state = {
            "highlight_color": QColor("#ffff66"),
            "text_color": QColor("#e74c3c"),
        }
        self.setMovable(False)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIconSize(QSize(18, 18))
        self._build()
        target.currentCharFormatChanged.connect(self._refresh_char_buttons)
        target.cursorPositionChanged.connect(self._refresh_block_buttons)
        target.selectionChanged.connect(self._refresh_block_buttons)
        self._refresh_char_buttons(target.currentCharFormat())
        self._refresh_block_buttons()

    # ------------------------------------------------------------------
    # Felépítés
    # ------------------------------------------------------------------
    def _build(self):
        self.heading_box = QComboBox(self)
        self.heading_box.addItems(HEADING_NAMES)
        self.heading_box.setToolTip(
            "Bekezdés stílusa: normál szöveg vagy 1-3. szintű cím (félkövér; Cím 1: 20 pt, Cím 2: 16 pt, "
            "Cím 3: 13 pt). A választás előre definiált méretet ad, ami utólag a Betűméret mezővel szabadon állítható.")
        self.heading_box.activated.connect(self._on_heading_chosen)
        self.addWidget(self.heading_box)

        self.act_bullet = QAction("Lista", self)
        self.act_bullet.setToolTip("Felsorolás: a kijelölt sorokból pontozott lista (újra kattintva megszűnik)")
        self.act_bullet.setCheckable(True)
        self.act_bullet.triggered.connect(lambda c: self._toggle_list(QTextListFormat.Style.ListDisc))
        self.addAction(self.act_bullet)

        self.act_number = QAction("1. lista", self)
        self.act_number.setToolTip("Számozott lista: a kijelölt sorokból számozott lista (újra kattintva megszűnik)")
        self.act_number.setCheckable(True)
        self.act_number.triggered.connect(lambda c: self._toggle_list(QTextListFormat.Style.ListDecimal))
        self.addAction(self.act_number)

        self.addSeparator()

        # --- Igazítás: nem kizárólagos, a kikapcsolt állapot a "nincs beállítva igazítás" ---
        self.align_actions = {}
        for key, label, tip in (
                (Qt.AlignmentFlag.AlignLeft, "Balra", "Balra igazítás (újra kattintva megszűnik a beállítás)"),
                (Qt.AlignmentFlag.AlignHCenter, "Középre", "Középre igazítás (újra kattintva megszűnik a beállítás)"),
                (Qt.AlignmentFlag.AlignRight, "Jobbra", "Jobbra igazítás (újra kattintva megszűnik a beállítás)")):
            act = QAction(label, self)
            act.setToolTip(tip)
            act.setCheckable(True)
            act.triggered.connect(lambda c, k=key: self._set_alignment(k, c))
            self.addAction(act)
            self.align_actions[key] = act
        self.act_align_left = self.align_actions[Qt.AlignmentFlag.AlignLeft]
        self.act_align_center = self.align_actions[Qt.AlignmentFlag.AlignHCenter]
        self.act_align_right = self.align_actions[Qt.AlignmentFlag.AlignRight]

        self.addSeparator()

        self.act_bold = QAction("Félkövér", self)
        self.act_bold.setToolTip("Félkövér (Ctrl+B)")
        self.act_bold.setCheckable(True)
        self.act_bold.setShortcut("Ctrl+B")
        self.act_bold.triggered.connect(lambda c: self._set_char_format(bold=c))
        self.addAction(self.act_bold)

        self.act_italic = QAction("Dőlt", self)
        self.act_italic.setToolTip("Dőlt (Ctrl+I)")
        self.act_italic.setCheckable(True)
        self.act_italic.setShortcut("Ctrl+I")
        self.act_italic.triggered.connect(lambda c: self._set_char_format(italic=c))
        self.addAction(self.act_italic)

        self.act_underline = QAction("Aláhúzott", self)
        self.act_underline.setToolTip("Aláhúzott (Ctrl+U). A felsorolásjelet nem húzza alá, csak a szöveget.")
        self.act_underline.setCheckable(True)
        self.act_underline.setShortcut("Ctrl+U")
        self.act_underline.triggered.connect(lambda c: self._set_char_format(underline=c))
        self.addAction(self.act_underline)

        self.addSeparator()

        # --- Kiemelés (szín-négyzet gomb + legördülő) ---
        self.highlight_btn = QToolButton(self)
        self.highlight_btn.setCheckable(True)
        self.highlight_btn.setText("Kiemelés")
        self.highlight_btn.setToolTip("Kiemelés: a kijelölt szöveg háttérszíne. A nyílra kattintva egyéni színt "
                                      "választhatsz. A felsorolásjelet nem tudja kiemelni.")
        self.highlight_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.highlight_btn.setIconSize(QSize(20, 20))
        self.highlight_btn.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        menu = QMenu(self.highlight_btn)
        act = QAction("Egyéni szín...", self)
        act.triggered.connect(self._pick_highlight_color)
        menu.addAction(act)
        self.highlight_btn.setMenu(menu)
        self.highlight_btn.toggled.connect(self._toggle_highlight)
        self.addWidget(self.highlight_btn)

        # --- Betűszín ---
        self.color_btn = QToolButton(self)
        self.color_btn.setCheckable(True)
        self.color_btn.setText("Betűszín")
        self.color_btn.setToolTip("Betűszín: a kijelölt szöveg színe. A nyílra kattintva egyéni színt választhatsz.")
        self.color_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.color_btn.setIconSize(QSize(20, 20))
        self.color_btn.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        menu = QMenu(self.color_btn)
        act = QAction("Egyéni szín...", self)
        act.triggered.connect(self._pick_text_color)
        menu.addAction(act)
        self.color_btn.setMenu(menu)
        # a betűszínnek nincs "kikapcsolt" állapota: mindig az utolsó színt alkalmazza
        self.color_btn.clicked.connect(
            lambda c: self._set_char_format(color=self._state["text_color"])
        )
        self.addWidget(self.color_btn)

        self.addSeparator()

        # --- Betűméret ---
        self.size_box = QDoubleSpinBox(self)
        self.size_box.setRange(6, 96)
        self.size_box.setDecimals(1)
        self.size_box.setSingleStep(1.0)
        self.size_box.setValue(11)
        self.size_box.setSuffix(" pt")
        self.size_box.setToolTip(
            "A kijelölt szöveg betűmérete (pt). Mindig a kurzornál lévő szöveg tényleges méretét mutatja; "
            "a címsorokét is át lehet állítani.")
        self.size_box.setFixedWidth(90)
        self.size_box.valueChanged.connect(lambda v: self._set_char_format(point_size=v))
        container = QWidget(self)
        lay = QVBoxLayout(container)
        lay.setContentsMargins(8, 2, 8, 2)
        lay.setSpacing(2)
        lay.addWidget(self.size_box)
        caption = QLabel("Betűméret")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(caption)
        self.addWidget(container)

        self.addSeparator()
        self.act_image = QAction("Kép", self)
        self.act_image.setToolTip("Kép beszúrása a kurzor helyére (a kép az adatbázisba kerül)")
        self.act_image.triggered.connect(lambda _c: self.image_requested.emit())
        self.addAction(self.act_image)

        self.refresh_icons()

    def refresh_icons(self):
        """Ikonok újrarajzolása (téma váltáskor a betűszín miatt)."""
        self.act_bold.setIcon(_text_icon("B", bold=True))
        self.act_italic.setIcon(_text_icon("I", italic=True))
        self.act_underline.setIcon(_text_icon("U", underline=True))
        self.act_bullet.setIcon(_text_icon("•"))
        for key, act in self.align_actions.items():
            act.setIcon(_align_icon(key))
        self.act_number.setIcon(_text_icon("1."))
        self.act_image.setIcon(_text_icon("▣"))
        self.highlight_btn.setIcon(_color_swatch_icon(self._state["highlight_color"]))
        self.color_btn.setIcon(_color_swatch_icon(self._state["text_color"]))

    # ------------------------------------------------------------------
    # Karakterformázás
    # ------------------------------------------------------------------
    def _set_char_format(self, *, bold=None, italic=None, underline=None,
                         color=None, background=None, point_size=None):
        fmt = QTextCharFormat()
        if bold is not None:
            fmt.setFontWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)  # Qt5 skála: 50 / 75
        if italic is not None:
            fmt.setFontItalic(italic)
        if underline is not None:
            fmt.setFontUnderline(underline)
        if color is not None:
            fmt.setForeground(color)
        if background is not None:
            fmt.setBackground(background)
        if point_size is not None:
            fmt.setFontPointSize(point_size)
        cursor = self.target.textCursor()
        if cursor.hasSelection():
            # NEM hívjuk a mergeCurrentCharFormat-ot: kijelöléssel a Qt a saját (következetlen)
            # sor-formátum szabályával még egyszer ráállna a teljes kijelölésre
            self._merge_into_selection(cursor.selectionStart(), cursor.selectionEnd(), fmt)
            self._refresh_char_buttons(self.target.textCursor().charFormat())
        else:                                                       # a következő gépelésre vonatkozik
            current = QTextCharFormat(self.target.currentCharFormat())
            current.merge(fmt)
            if point_size is not None:                              # a relatív/pixeles méret ne írja felül
                current = clear_format_size_overrides(current)
            self.target.setCurrentCharFormat(current)
        self.target.setFocus()

    def _merge_into_selection(self, start: int, end: int, fmt: QTextCharFormat) -> None:
        """A formátum soronként a kijelölt szövegre, és ha a sor teljes szövege ki van jelölve,
        a sor saját formátumára is (ez adja pl. a felsorolásjel méretét/színét).

        A Qt többsoros kijelölésnél a sor-formátumot következetlenül állítja (az első kijelölt
        sorét kihagyja, a kijelölés végén lévő következő sorét viszont átírhatja), ezért itt
        soronként, pontosan alkalmazzuk."""
        doc = self.target.document()
        # A sor-formátum (a felsorolásjel) az aláhúzást sosem kapja meg: a jel és a szöveg közti
        # tér nem húzható alá, így a jel külön aláhúzva törtnek látszana. Explicit "nincs aláhúzás"
        # azt is eltünteti, ami korábbi mentésből már rajta lenne.
        marker_fmt = QTextCharFormat(fmt)
        if fmt.hasProperty(QTextFormat.Property.TextUnderlineStyle) or fmt.hasProperty(QTextFormat.Property.FontUnderline):
            marker_fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.NoUnderline)
        edit = QTextCursor(doc)
        edit.beginEditBlock()
        block = doc.findBlock(start)
        while block.isValid() and block.position() <= end:
            b_start = block.position()
            b_end = b_start + block.length() - 1            # a sor szövegének vége (elválasztó nélkül)
            if b_start == end and end > start:               # a kijelölés az előző sor végén ér véget
                break
            lo, hi = max(start, b_start), min(end, b_end)
            if hi > lo:
                part = QTextCursor(doc)
                part.setPosition(lo)
                part.setPosition(hi, QTextCursor.MoveMode.KeepAnchor)
                part.mergeCharFormat(fmt)
            if start <= b_start and end >= b_end:            # a sor teljes szövege kijelölve
                block_cursor = QTextCursor(block)
                block_cursor.mergeBlockCharFormat(marker_fmt)
                if fmt.hasProperty(QTextFormat.Property.FontPointSize):
                    block_cursor.setBlockCharFormat(clear_format_size_overrides(block_cursor.blockCharFormat()))
            block = block.next()
        if fmt.hasProperty(QTextFormat.Property.FontPointSize):
            clear_size_overrides(doc, start, end)            # a címsor-címkék relatív mérete ne írja felül
        edit.endEditBlock()

    def _pick_highlight_color(self):
        color = QColorDialog.getColor(self._state["highlight_color"], self)
        if not color.isValid():
            return
        self._state["highlight_color"] = color
        self.highlight_btn.setIcon(_color_swatch_icon(color))
        self.highlight_btn.setChecked(True)
        self._set_char_format(background=color)

    def _toggle_highlight(self, checked):
        if checked:
            self._set_char_format(background=self._state["highlight_color"])
        else:
            self._set_char_format(background=QBrush(Qt.BrushStyle.NoBrush))

    def _pick_text_color(self):
        color = QColorDialog.getColor(self._state["text_color"], self)
        if not color.isValid():
            return
        self._state["text_color"] = color
        self.color_btn.setIcon(_color_swatch_icon(color))
        self.color_btn.setChecked(True)
        self._set_char_format(color=color)

    # ------------------------------------------------------------------
    # Bekezdésformázás (címsor, lista)
    # ------------------------------------------------------------------
    def _selected_blocks(self):
        cursor = self.target.textCursor()
        doc = self.target.document()
        first = doc.findBlock(cursor.selectionStart())
        last = doc.findBlock(cursor.selectionEnd())
        blocks = []
        block = first
        while block.isValid():
            blocks.append(block)
            if block == last:
                break
            block = block.next()
        return blocks

    def _set_alignment(self, alignment, on):
        """Igazítás a kijelölt blokkokra; kikapcsolva a beállítás megszűnik (nincs igazítás)."""
        cursor = self.target.textCursor()
        cursor.beginEditBlock()
        for block in self._selected_blocks():
            c = QTextCursor(block)
            fmt = c.blockFormat()
            if on:
                fmt.setAlignment(alignment | Qt.AlignmentFlag.AlignAbsolute)
            else:
                fmt.clearProperty(QTextFormat.Property.BlockAlignment)
            c.setBlockFormat(fmt)
        cursor.endEditBlock()
        self._refresh_block_buttons()

    def _block_alignment(self, block):
        """A blokk kifejezetten beállított igazítása (AlignLeft/HCenter/Right) vagy None."""
        fmt = block.blockFormat()
        if not fmt.hasProperty(QTextFormat.Property.BlockAlignment):
            return None
        a = fmt.alignment()
        for key in self.align_actions:
            if a & key:
                return key
        return None

    def _on_heading_chosen(self, index):
        level = index  # 0 = normál, 1..3 = címsor
        base = self.target.document().defaultFont().pointSizeF()
        if base <= 0:
            base = 11.0
        edit = self.target.textCursor()
        edit.beginEditBlock()
        for block in self._selected_blocks():
            cur = QTextCursor(block)
            bf = cur.blockFormat()
            bf.setHeadingLevel(level)
            cur.setBlockFormat(bf)
            cur.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            cur.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            fmt = QTextCharFormat()
            if level:
                fmt.setFontWeight(QFont.Weight.Bold)
                fmt.setFontPointSize(HEADING_STYLES[level])
            else:
                fmt.setFontWeight(QFont.Weight.Normal)
                fmt.setFontPointSize(base)
            cur.mergeCharFormat(fmt)
            block_cursor = QTextCursor(block)
            block_cursor.mergeBlockCharFormat(fmt)
            end = block.position() + block.length() - 1
            clear_size_overrides(self.target.document(), block.position(), end)
            block_cursor.setBlockCharFormat(clear_format_size_overrides(block_cursor.blockCharFormat()))
        edit.endEditBlock()
        self.target.setFocus()
        self._refresh_block_buttons()

    def _toggle_list(self, style):
        cursor = self.target.textCursor()
        current = cursor.currentList()
        cursor.beginEditBlock()
        if current is not None and current.format().style() == style:
            for block in self._selected_blocks():
                lst = block.textList()
                if lst is not None:
                    lst.remove(block)
                    bf = QTextCursor(block).blockFormat()
                    bf.setIndent(0)
                    QTextCursor(block).setBlockFormat(bf)
        else:
            fmt = QTextListFormat()
            fmt.setStyle(style)
            cursor.createList(fmt)
        cursor.endEditBlock()
        self.target.setFocus()
        self._refresh_block_buttons()

    # ------------------------------------------------------------------
    # Gombállapotok a kurzor pozíciója szerint
    # ------------------------------------------------------------------
    def _refresh_block_buttons(self):
        cursor = self.target.textCursor()
        level = cursor.blockFormat().headingLevel()
        lst = cursor.currentList()
        style = lst.format().style() if lst is not None else None
        for w in (self.heading_box, self.act_bullet, self.act_number):
            w.blockSignals(True)
        self.heading_box.setCurrentIndex(level if 0 <= level <= 3 else 0)
        self.act_bullet.setChecked(style == QTextListFormat.Style.ListDisc)
        self.act_number.setChecked(style == QTextListFormat.Style.ListDecimal)
        for w in (self.heading_box, self.act_bullet, self.act_number):
            w.blockSignals(False)
        values = {self._block_alignment(b) for b in self._selected_blocks()}
        common = values.pop() if len(values) == 1 else None
        for key, act in self.align_actions.items():
            act.blockSignals(True)
            act.setChecked(key == common)
            act.blockSignals(False)

    def _refresh_char_buttons(self, fmt: QTextCharFormat):
        widgets = (self.act_bold, self.act_italic, self.act_underline,
                   self.highlight_btn, self.color_btn)
        for w in widgets:
            w.blockSignals(True)

        self.act_bold.setChecked(fmt.fontWeight() > QFont.Weight.Normal)
        self.act_italic.setChecked(fmt.fontItalic())
        self.act_underline.setChecked(fmt.fontUnderline())

        bg = fmt.background()
        has_highlight = bg.style() != Qt.BrushStyle.NoBrush and bg.color().alpha() > 0
        self.highlight_btn.setChecked(has_highlight)
        if has_highlight:
            self._state["highlight_color"] = bg.color()
        self.highlight_btn.setIcon(_color_swatch_icon(self._state["highlight_color"]))

        fg = fmt.foreground()
        default_color = self.target.palette().color(self.target.foregroundRole())
        has_custom = fg.style() != Qt.BrushStyle.NoBrush and fg.color() != default_color
        self.color_btn.setChecked(has_custom)
        if has_custom:
            self._state["text_color"] = fg.color()
        self.color_btn.setIcon(_color_swatch_icon(self._state["text_color"]))

        for w in widgets:
            w.blockSignals(False)

        # a Betűméret mező a kurzornál lévő szöveg tényleges méretét mutatja (címsorokét is)
        default = self.target.document().defaultFont().pointSizeF()
        size = effective_point_size(fmt, default if default > 0 else 10.0)
        self.size_box.blockSignals(True)
        self.size_box.setValue(size)
        self.size_box.blockSignals(False)
