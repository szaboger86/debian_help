"""Igazítás-gombok: négy állapot (balra/középre/jobbra/nincs), több blokk, mentés-visszatöltés."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QTextCursor, QTextDocument, QTextFormat  # noqa: E402
from PySide6.QtWidgets import QApplication, QTextEdit  # noqa: E402

app = QApplication.instance() or QApplication([])

from sugo.html_export import export_html  # noqa: E402
from sugo.richtext_toolbar import RichTextToolbar  # noqa: E402

AL, AC, AR = Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignHCenter, Qt.AlignmentFlag.AlignRight


class AlignmentTests(unittest.TestCase):
    def setUp(self):
        self.edit = QTextEdit()
        self.edit.setHtml("<h2>Cím</h2><p>egy</p><ul><li>pont</li></ul><p>négy</p>")
        self.tb = RichTextToolbar(self.edit)

    def block(self, i):
        return self.edit.document().findBlockByNumber(i)

    def select(self, a, b=None):
        b = a if b is None else b
        c = QTextCursor(self.block(a))
        c.setPosition(self.block(b).position() + self.block(b).length() - 1, QTextCursor.MoveMode.KeepAnchor)
        self.edit.setTextCursor(c)

    def pressed(self):
        return {k: act.isChecked() for k, act in self.tb.align_actions.items()}

    def explicit(self, i):
        return self.block(i).blockFormat().hasProperty(QTextFormat.Property.BlockAlignment)

    def test_unset_means_nothing_pressed(self):
        self.select(1)
        self.assertFalse(any(self.pressed().values()))

    def test_set_each_and_state(self):
        for key, act in self.tb.align_actions.items():
            self.select(1)
            act.trigger()
            self.assertEqual([k for k, v in self.pressed().items() if v], [key])
            self.assertTrue(self.explicit(1))

    def test_click_again_clears(self):
        self.select(1)
        self.tb.act_align_center.trigger()
        self.tb.act_align_center.trigger()
        self.assertFalse(self.explicit(1))
        self.assertFalse(any(self.pressed().values()))

    def test_switch_replaces(self):
        self.select(1)
        self.tb.act_align_center.trigger()
        self.tb.act_align_right.trigger()
        self.assertEqual([k for k, v in self.pressed().items() if v], [AR])

    def test_multi_block_and_mixed(self):
        self.select(0, 3)
        self.tb.act_align_center.trigger()
        for i in range(4):
            self.assertTrue(self.block(i).blockFormat().alignment() & AC)
        self.select(1)
        self.tb.act_align_right.trigger()
        self.select(0, 3)
        self.assertFalse(any(self.pressed().values()))       # vegyes: egyik sincs benyomva
        self.select(0)
        self.assertTrue(self.pressed()[AC])

    def test_follows_cursor(self):
        self.select(1)
        self.tb.act_align_right.trigger()
        self.select(3)
        self.assertFalse(any(self.pressed().values()))
        self.select(1)
        self.assertTrue(self.pressed()[AR])

    def test_roundtrip_including_left(self):
        for i, act in ((0, self.tb.act_align_left), (1, self.tb.act_align_center),
                       (2, self.tb.act_align_left), (3, self.tb.act_align_right)):
            self.select(i)
            act.trigger()
        html = export_html(self.edit.document())
        doc = QTextDocument()
        doc.setHtml(html)
        self.assertEqual(doc.blockCount(), 4)
        want = [AL, AC, AL, AR]
        for i, w in enumerate(want):
            fmt = doc.findBlockByNumber(i).blockFormat()
            self.assertTrue(fmt.hasProperty(QTextFormat.Property.BlockAlignment), i)
            self.assertTrue(fmt.alignment() & w, i)
        # a második mentés ugyanazt adja
        self.assertEqual(export_html(doc).count("text-align:left"), 2)

    def test_unset_stays_unset_after_roundtrip(self):
        doc = QTextDocument()
        doc.setHtml(export_html(self.edit.document()))
        for i in range(doc.blockCount()):
            self.assertFalse(doc.findBlockByNumber(i).blockFormat().hasProperty(QTextFormat.Property.BlockAlignment))

    def test_icons_and_tooltips(self):
        for act in self.tb.align_actions.values():
            self.assertFalse(act.icon().isNull())
            self.assertTrue(act.toolTip())


if __name__ == "__main__":
    unittest.main()
