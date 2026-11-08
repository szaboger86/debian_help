"""A betűméretek rendbetétele és a címsorok méretezhetősége."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QTextCharFormat, QTextCursor, QTextFormat  # noqa: E402
from PySide6.QtWidgets import QApplication, QTextEdit  # noqa: E402

app = QApplication.instance() or QApplication([])

from sugo.html_export import export_html  # noqa: E402
from sugo.richtext_toolbar import HEADING_STYLES, RichTextToolbar  # noqa: E402
from sugo.text_sizes import (  # noqa: E402
    clear_size_overrides, effective_point_size, normalize_font_sizes,
)
from tests.test_gui import GuiTestCase  # noqa: E402

P = QTextFormat.Property


def height(edit: QTextEdit) -> float:
    edit.document().setTextWidth(600)
    return edit.document().size().height()


def make(html: str) -> QTextEdit:
    edit = QTextEdit()
    edit.setHtml(html)
    return edit


def first_format(edit: QTextEdit, block: int = 0) -> QTextCharFormat:
    return edit.document().findBlockByNumber(block).begin().fragment().charFormat()


def select_block(edit: QTextEdit, block: int = 0):
    cursor = QTextCursor(edit.document().findBlockByNumber(block))
    cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
    edit.setTextCursor(cursor)


def has_overrides(edit: QTextEdit) -> bool:
    doc = edit.document()
    for i in range(doc.blockCount()):
        it = doc.findBlockByNumber(i).begin()
        while not it.atEnd():
            f = it.fragment().charFormat()
            if not f.isImageFormat() and (f.hasProperty(P.FontSizeAdjustment) or f.property(P.FontPixelSize)):
                return True
            it += 1
    return False


HEADINGS = {f"h{n}": f"<h{n}>Cím</h{n}>" for n in range(1, 7)}
HEADINGS["h1 xx-large"] = '<h1><span style=" font-size:xx-large; font-weight:600;">Cím</span></h1>'
HEADINGS["h2 pt"] = '<h2><span style=" font-size:20pt; font-weight:600;">Cím</span></h2>'


class TestNormalize(unittest.TestCase):
    def test_original_problem_heading_size_was_ignored(self):
        """A kiinduló hiba: egy betöltött címsor betűmérete a pontméret-állításra nem reagált."""
        edit = make("<h1>Cím</h1>")
        before = height(edit)
        cursor = QTextCursor(edit.document())
        cursor.select(QTextCursor.SelectionType.Document)
        fmt = QTextCharFormat()
        fmt.setFontPointSize(40)
        cursor.mergeCharFormat(fmt)
        self.assertEqual(height(edit), before)                        # egyszerű merge-dzsel nem változik

    def test_look_is_preserved_for_every_heading_form(self):
        for label, html in HEADINGS.items():
            edit = make(html)
            before = height(edit)
            normalize_font_sizes(edit.document())
            if label == "h2 pt":      # a HTML kifejezett 20 pt-ot ír: ezt a Qt eddig figyelmen kívül hagyta
                self.assertGreater(height(edit), before, label)
            else:                     # minden másnál a kinézet pontosan ugyanaz marad
                self.assertAlmostEqual(height(edit), before, delta=1.0, msg=label)
            self.assertFalse(has_overrides(edit), label)

    def test_pixel_sizes_become_points(self):
        edit = make('<h4 style="font-size:16px">Cím</h4>')
        self.assertEqual(normalize_font_sizes(edit.document()), 1)
        self.assertEqual(first_format(edit).fontPointSize(), 12.0)    # 16 px = 12 pt
        self.assertFalse(has_overrides(edit))

    def test_explicit_point_size_wins_over_the_heading_tag(self):
        edit = make('<h1><span style=" font-size:20pt; font-weight:600;">Cím</span></h1>')
        normalize_font_sizes(edit.document())
        self.assertEqual(first_format(edit).fontPointSize(), 20.0)

    def test_keyword_and_default_heading_sizes_become_their_rendered_size(self):
        edit = make("<h1>Cím</h1>")
        rendered = effective_point_size(first_format(edit))
        normalize_font_sizes(edit.document())
        self.assertEqual(first_format(edit).fontPointSize(), rendered)
        self.assertGreater(rendered, 14)

    def test_is_idempotent_and_ignores_plain_text(self):
        edit = make("<h2>Cím</h2><p>szöveg</p>")
        self.assertGreater(normalize_font_sizes(edit.document()), 0)
        self.assertEqual(normalize_font_sizes(edit.document()), 0)
        plain = make("<p>sima szöveg</p>")
        self.assertEqual(normalize_font_sizes(plain.document()), 0)

    def test_other_formatting_is_preserved(self):
        edit = make('<h2><a href="http://pelda.hu"><i>link</i></a> <span style="color:#ff0000">piros</span> '
                    '<b>fett</b></h2>')
        normalize_font_sizes(edit.document())
        it = edit.document().findBlockByNumber(0).begin()
        seen = {}
        while not it.atEnd():
            frag = it.fragment()
            seen[frag.text().strip()] = frag.charFormat()
            it += 1
        self.assertEqual(seen["link"].anchorHref(), "http://pelda.hu")
        self.assertTrue(seen["link"].fontItalic())
        self.assertEqual(seen["piros"].foreground().color().name(), "#ff0000")
        self.assertGreater(seen["fett"].fontWeight(), 500)

    def test_images_are_left_alone(self):
        edit = make('<h2><img src="sugo-asset:1" width="10" height="10"> szöveg</h2>')
        normalize_font_sizes(edit.document())
        found = False
        it = edit.document().findBlockByNumber(0).begin()
        while not it.atEnd():
            fmt = it.fragment().charFormat()
            if fmt.isImageFormat():
                found = True
                self.assertEqual(fmt.toImageFormat().name(), "sugo-asset:1")
                self.assertEqual(fmt.toImageFormat().width(), 10)
            it += 1
        self.assertTrue(found)

    def test_clear_size_overrides_only_touches_the_given_range(self):
        edit = make("<h1>első</h1><h1>második</h1>")
        doc = edit.document()
        block = doc.findBlockByNumber(0)
        clear_size_overrides(doc, block.position(), block.position() + block.length() - 1)
        self.assertFalse(first_format(edit, 0).hasProperty(P.FontSizeAdjustment))
        self.assertTrue(first_format(edit, 1).hasProperty(P.FontSizeAdjustment))


class TestHeadingsAreResizable(unittest.TestCase):
    def setUp(self):
        self.edit = QTextEdit()
        self.tb = RichTextToolbar(self.edit)

    def load(self, html):
        self.edit.setHtml(html)
        normalize_font_sizes(self.edit.document())

    def reload(self):
        html = export_html(self.edit.document())
        self.edit.setHtml(html)
        normalize_font_sizes(self.edit.document())

    def test_every_heading_form_can_be_resized_and_keeps_the_size_after_save_and_reload(self):
        for label, html in HEADINGS.items():
            self.load(html)
            before = height(self.edit)
            select_block(self.edit)
            self.tb.size_box.setValue(30)
            self.assertGreater(height(self.edit), before, label)
            self.assertEqual(first_format(self.edit).fontPointSize(), 30.0, label)
            self.reload()
            self.assertEqual(first_format(self.edit).fontPointSize(), 30.0, f"{label}: újratöltés után")
            self.assertGreater(height(self.edit), 55, label)

    def test_px_heading_is_resizable(self):
        self.load('<h4 style="font-size:16px">Cím</h4>')
        select_block(self.edit)
        self.tb.size_box.setValue(26)
        self.assertEqual(first_format(self.edit).fontPointSize(), 26.0)
        self.reload()
        self.assertEqual(first_format(self.edit).fontPointSize(), 26.0)

    def test_size_box_shows_the_real_size_under_the_cursor(self):
        self.load("<h1>Cím</h1><p>szöveg</p>")
        heading_size = first_format(self.edit, 0).fontPointSize()
        self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(0)))
        self.assertAlmostEqual(self.tb.size_box.value(), heading_size, places=1)
        self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(1)))
        self.assertAlmostEqual(self.tb.size_box.value(), self.edit.document().defaultFont().pointSizeF(), places=1)
        self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(0)))
        self.assertAlmostEqual(self.tb.size_box.value(), heading_size, places=1)

    def test_moving_the_cursor_does_not_change_the_document(self):
        self.load("<h1>Cím</h1><p>szöveg</p>")
        self.edit.document().setModified(False)
        for i in (0, 1, 0, 1):
            self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(i)))
        self.assertFalse(self.edit.document().isModified())

    def test_heading_styles_have_predefined_size_and_are_bold(self):
        self.load("<p>Egy sor</p>")
        for level in (1, 2, 3):
            self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(0)))
            self.tb._on_heading_chosen(level)
            fmt = first_format(self.edit)
            self.assertEqual(fmt.fontPointSize(), HEADING_STYLES[level])
            self.assertGreater(fmt.fontWeight(), 500)
            self.assertFalse(has_overrides(self.edit))
            self.assertAlmostEqual(self.tb.size_box.value(), HEADING_STYLES[level], places=1)

    def test_predefined_heading_size_can_be_changed_afterwards_and_persists(self):
        self.load("<p>Egy sor</p>")
        self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(0)))
        self.tb._on_heading_chosen(1)
        select_block(self.edit)
        self.tb.size_box.setValue(26)
        self.assertEqual(first_format(self.edit).fontPointSize(), 26.0)
        self.reload()
        self.assertEqual(first_format(self.edit).fontPointSize(), 26.0)
        self.assertEqual(self.edit.document().findBlockByNumber(0).blockFormat().headingLevel(), 1)

    def test_back_to_normal_text_gives_the_default_size(self):
        self.load("<h1>Cím</h1>")
        self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(0)))
        self.tb._on_heading_chosen(0)
        fmt = first_format(self.edit)
        self.assertAlmostEqual(fmt.fontPointSize(), self.edit.document().defaultFont().pointSizeF(), places=1)
        self.assertLessEqual(fmt.fontWeight(), 500)

    def test_typing_in_a_heading_uses_the_chosen_size(self):
        self.load("<h2>Cím</h2>")
        cursor = QTextCursor(self.edit.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.edit.setTextCursor(cursor)
        self.tb.size_box.setValue(24)                                 # kijelölés nélkül: a következő gépelésre
        self.edit.insertPlainText("új")
        it = self.edit.document().findBlockByNumber(0).begin()
        sizes = []
        while not it.atEnd():
            sizes.append((it.fragment().text(), it.fragment().charFormat().fontPointSize()))
            it += 1
        self.assertIn(("új", 24.0), [(t, s) for t, s in sizes if t == "új"])

    def test_size_box_tooltip_and_heading_tooltip_explain_it(self):
        self.assertIn("címsorokét", self.tb.size_box.toolTip())
        self.assertIn("előre definiált", self.tb.heading_box.toolTip())
        self.assertIn("20 pt", self.tb.heading_box.toolTip())


class TestEditorFlow(GuiTestCase):
    def open_page_with(self, html):
        node = self.win.store.add_page(None, "Teszt oldal", html)
        self.win.topics.reload(select_id=node)
        self.win.open_topic(node)
        return node

    def test_start_editing_normalizes_without_counting_as_a_change(self):
        self.open_page_with('<h1><span style=" font-size:xx-large; font-weight:600;">Cím</span></h1><p>szöveg</p>')
        self.assertTrue(has_overrides(self.v.browser))                # olvasó nézetben még az eredeti
        self.win.action_edit.trigger()
        doc = self.v.browser.document()
        self.assertFalse(has_overrides(self.v.browser))
        self.assertFalse(doc.isModified())
        self.assertFalse(doc.isUndoAvailable())
        self.assertNotIn("nincs mentve", self.v.status_label.text())

    def test_done_without_changes_does_not_touch_the_stored_page(self):
        node = self.open_page_with("<h2>Cím</h2><p>szöveg</p>")
        stored = self.win.store.page_html(node)
        snapshots = len(self.win.store.snapshots(node))
        self.win.action_edit.trigger()
        self.v.finish_editing()
        self.assertEqual(self.win.store.page_html(node), stored)
        self.assertEqual(len(self.win.store.snapshots(node)), snapshots)

    def test_resized_heading_is_saved_and_shown_again_when_editing_later(self):
        node = self.open_page_with("<h1>Cím</h1><p>szöveg</p>")
        self.win.action_edit.trigger()
        select_block(self.v.browser)
        self.v.toolbar.size_box.setValue(28)
        self.assertTrue(self.v.is_modified())
        self.assertTrue(self.v.save_current())
        self.assertIn("font-size:28pt", self.win.store.page_html(node))
        self.v.finish_editing()
        self.win.open_topic(self.page_id("Üdvözöllek!"))               # el és vissza
        self.win.open_topic(node)
        self.win.action_edit.trigger()
        self.v.browser.setTextCursor(QTextCursor(self.v.browser.document().findBlockByNumber(0)))
        self.assertAlmostEqual(self.v.toolbar.size_box.value(), 28.0, places=1)
        self.assertEqual(first_format(self.v.browser).fontPointSize(), 28.0)

    def test_original_px_heading_page_becomes_editable(self):
        node = self.open_page_with('<h4 style="font-size:16px">Régi cím</h4>')
        self.win.action_edit.trigger()
        select_block(self.v.browser)
        self.v.toolbar.size_box.setValue(22)
        self.v.save_current()
        self.assertIn("font-size:22pt", self.win.store.page_html(node))


class TestRealPages(unittest.TestCase):
    def test_every_original_and_converted_page_normalizes_cleanly(self):
        pages = sorted((ROOT / "archive_html").rglob("*.html")) + sorted((ROOT / "sources").rglob("*.html"))
        pages = [p for p in pages if p.stat().st_size > 0]
        if not pages:
            self.skipTest("nincsenek oldalak")
        for path in pages:
            edit = make(path.read_text(encoding="utf-8"))
            before = height(edit)
            normalize_font_sizes(edit.document())
            self.assertFalse(has_overrides(edit), path.name)
            if before > 0:
                self.assertLess(abs(height(edit) - before) / before, 0.35, f"{path.name}: a kinézet túl sokat változott")
            self.assertEqual(normalize_font_sizes(edit.document()), 0, path.name)
        self.assertTrue(pages)


if __name__ == "__main__":
    unittest.main()
