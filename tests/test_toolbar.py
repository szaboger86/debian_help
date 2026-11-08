"""A formázó eszköztár tesztjei: soronkénti formázás, felsorolásjel mérete, gombállapotok."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor, QTextListFormat  # noqa: E402
from PySide6.QtWidgets import QApplication, QTextEdit  # noqa: E402

app = QApplication.instance() or QApplication([])

from sugo.richtext_toolbar import RichTextToolbar  # noqa: E402


def _underline(on):
    fmt = QTextCharFormat()
    fmt.setFontUnderline(on)
    return fmt


class ToolbarTestCase(unittest.TestCase):
    def setUp(self):
        self.edit = QTextEdit()
        self.edit.setHtml("<p>egy</p><p>kettő</p><p>három</p><p>négy</p>")
        self.tb = RichTextToolbar(self.edit)

    def block(self, i):
        return self.edit.document().findBlockByNumber(i)

    def sizes(self):
        """[(szöveg-méret, sor-formátum/jelző méret)] soronként."""
        return [(round(self.block(i).begin().fragment().charFormat().fontPointSize()),
                 round(self.block(i).charFormat().fontPointSize())) for i in range(4)]

    def select(self, first_block, last_block=None, to_block_start=False):
        c = QTextCursor(self.block(first_block))
        if to_block_start:
            c.movePosition(QTextCursor.MoveOperation.Down, QTextCursor.MoveMode.KeepAnchor)      # a következő sor elejéig
        elif last_block is None:
            c.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        else:
            c.setPosition(self.block(last_block).position() + self.block(last_block).length() - 1,
                          QTextCursor.MoveMode.KeepAnchor)
        self.edit.setTextCursor(c)


class TestListMarkerFormatting(ToolbarTestCase):
    def bullets_then_size(self, size=24):
        self.tb._toggle_list(QTextListFormat.Style.ListDisc)
        self.tb.size_box.setValue(size)

    def test_all_lines_selected_every_marker_follows(self):
        self.select(0, 3)
        self.bullets_then_size()
        self.assertEqual(self.sizes(), [(24, 24)] * 4)

    def test_first_selected_line_marker_follows(self):             # a bejelentett hiba
        self.select(1, 3)
        self.bullets_then_size()
        self.assertEqual(self.sizes(), [(0, 0), (24, 24), (24, 24), (24, 24)])

    def test_selection_ending_at_next_line_start_leaves_next_line_alone(self):
        self.select(1, to_block_start=True)
        self.bullets_then_size()
        self.assertEqual(self.sizes(), [(0, 0), (24, 24), (0, 0), (0, 0)])

    def test_partial_line_selection_changes_text_only(self):
        c = QTextCursor(self.block(1))
        c.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, 2)       # "ke"
        self.edit.setTextCursor(c)
        self.tb._toggle_list(QTextListFormat.Style.ListDisc)
        self.tb.size_box.setValue(24)
        self.assertEqual(self.block(1).charFormat().fontPointSize(), 0)    # a jelző érintetlen
        self.assertEqual(self.block(1).begin().fragment().charFormat().fontPointSize(), 24)

    def test_bullets_present_on_all_selected_lines(self):
        self.select(0, 3)
        self.tb._toggle_list(QTextListFormat.Style.ListDisc)
        self.assertTrue(all(self.block(i).textList() is not None for i in range(4)))

    def test_bold_and_color_reach_markers_too(self):
        self.select(0, 3)
        self.tb._toggle_list(QTextListFormat.Style.ListDisc)
        self.tb._set_char_format(bold=True, color=QColor("#e74c3c"))
        for i in range(4):
            fmt = self.block(i).charFormat()
            self.assertGreater(fmt.fontWeight(), QFont.Weight.Normal)
            self.assertEqual(fmt.foreground().color().name(), "#e74c3c")

    def test_underline_applies_to_text_but_not_to_marker(self):
        self.select(0, 3)
        self.tb._toggle_list(QTextListFormat.Style.ListDecimal)
        self.tb.act_underline.trigger()
        for i in range(4):
            self.assertTrue(self.block(i).begin().fragment().charFormat().fontUnderline())
            self.assertFalse(self.block(i).charFormat().fontUnderline())

    def test_underline_off_also_clears_marker_underlined_earlier(self):
        self.select(0, 3)
        self.tb._toggle_list(QTextListFormat.Style.ListDecimal)
        pre = QTextCharFormat()
        pre.setFontUnderline(True)
        for i in range(4):                                    # korábbi mentésből aláhúzott jelző
            QTextCursor(self.block(i)).mergeBlockCharFormat(pre)
        self.select(0, 3)
        self.tb._merge_into_selection(0, self.edit.document().characterCount() - 1, _underline(False))
        for i in range(4):
            self.assertFalse(self.block(i).charFormat().fontUnderline())

    def test_no_selection_only_sets_typing_format(self):
        c = QTextCursor(self.block(1))
        self.edit.setTextCursor(c)
        self.tb.size_box.setValue(30)
        self.assertEqual(self.sizes(), [(0, 0)] * 4)                       # a dokumentum nem változott
        self.assertEqual(self.edit.currentCharFormat().fontPointSize(), 30)


class TestButtonStates(ToolbarTestCase):
    def test_bold_button_reflects_selection_and_toggles_off(self):
        self.select(1)
        self.tb.act_bold.trigger()                                          # be
        self.assertTrue(self.tb.act_bold.isChecked())
        self.assertGreater(self.block(1).begin().fragment().charFormat().fontWeight(), QFont.Weight.Normal)
        self.tb.act_bold.trigger()                                          # ki
        self.assertFalse(self.tb.act_bold.isChecked())
        self.assertLessEqual(self.block(1).begin().fragment().charFormat().fontWeight(), QFont.Weight.Normal)

    def test_underline_and_highlight_on_selection(self):
        self.select(2)
        self.tb.act_underline.trigger()
        self.tb._toggle_highlight(True)
        fmt = self.block(2).begin().fragment().charFormat()
        self.assertTrue(fmt.fontUnderline())
        self.assertEqual(fmt.background().color().name(), "#ffff66")

    def test_toggle_list_off_removes_bullets(self):
        self.select(0, 3)
        self.tb._toggle_list(QTextListFormat.Style.ListDisc)
        self.tb._toggle_list(QTextListFormat.Style.ListDisc)
        self.assertTrue(all(self.block(i).textList() is None for i in range(4)))

    def test_heading_choice_applies_to_every_selected_line_and_marker(self):
        self.select(0, 1)
        self.tb._on_heading_chosen(2)
        for i in (0, 1):
            self.assertEqual(self.block(i).blockFormat().headingLevel(), 2)
            self.assertGreater(self.block(i).charFormat().fontPointSize(), 0)
        self.assertEqual(self.block(2).blockFormat().headingLevel(), 0)


if __name__ == "__main__":
    unittest.main()
