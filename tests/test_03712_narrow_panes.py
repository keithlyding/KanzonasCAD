"""The panes at the right can be made narrow (the owner, Dec 13 2026: "it looks like the pane(s)
at the right have a minimum width, which is a little too large. Can you allow it to go smaller
please?"). A footprint's long name held Properties at about 345 pixels, Trace's one-line
header held it at about 400 and Check project's summary at up to about 470: each is now a
fit_label.FitLabel, which wraps and shortens a word too long for it in the middle."""
import sys
import unittest

from PySide6.QtWidgets import QApplication

from tests.test_025_properties_panel import Base

from kanzonascad import model as M
from kanzonascad.fit_label import FitLabel

LONG = "29_87567402_hi_1_0_in_A84XM7818FTCLPG_hi_cl_1300"
NARROW = 200        # a pane this narrow is allowed: each was far wider before


class NarrowPanesTest(Base):
    def long_footprint(self):
        with self.p.edit("long") as ed:
            ed.block(M.renamed_block(self.fpdef, LONG))
            return ed.add(self.s, M.Insert(LONG, (3, 3), defn=self.p.blocks[LONG]))

    def test_properties_with_a_long_footprint_name(self):
        fp = self.long_footprint()
        self.win.properties()
        self.select(self.s.entities[fp.id])
        self.assertIn(LONG, self.win.props_panel.header.text())
        # (the pane's own minimum: the dock's is worked out from it when it lays out again)
        self.assertLess(self.win.props_panel.minimumSizeHint().width(), NARROW)
        self.assertEqual(self.w("block").text(), LONG)
        self.assertEqual(self.w("block").toolTip(), LONG)

    def test_trace_and_check_project(self):
        self.win.trace_dock.show()
        self.win.checks_dock.show()
        self.win.checks_panel.head.setText(
            "12 errors, 40 warnings, 3 informations, 7 marked OK, " + LONG)
        QApplication.processEvents()
        for d in (self.win.trace_dock, self.win.checks_dock):
            self.assertLess(d.widget().minimumSizeHint().width(), NARROW, d.windowTitle())

    def test_a_long_word_is_shortened_in_the_middle_and_copied_whole(self):
        # (in a window, as in a panel: a label shown as a window of its own is held wider
        # than 120 pixels by Windows, which keeps a window's title bar whole; 0.37.12's build)
        from PySide6.QtWidgets import QWidget
        box = QWidget()
        box.resize(900, 100)
        lab = FitLabel("Footprint (" + LONG + ")", box)
        lab.setGeometry(0, 0, 120, 40)
        box.show()
        QApplication.processEvents()
        self.assertEqual(lab.width(), 120)
        shown = label_shows(lab)
        # (what is too wide is worked out from the label's own font: Qt's offscreen platform
        # on Windows measured the long word as fitting in 120 pixels, 0.37.12's build; on
        # Linux, where the tests have real fonts, it must be too wide, so this is tested)
        fm = lab.fontMetrics()
        room = lab.contentsRect().width() - 2
        word = "(" + LONG + ")"
        wide = fm.horizontalAdvance(word)
        if sys.platform.startswith("linux"):
            self.assertGreater(wide, room)
        for w in shown.split(" "):
            self.assertLessEqual(fm.horizontalAdvance(w), room, "%r shown whole" % w)
        if wide > room:
            self.assertIn("…", shown)
        else:
            self.assertEqual(shown, lab.text(), "%r measured %s of %s" % (word, wide, room))
        self.assertTrue(shown.startswith("Footprint"))
        self.assertTrue(shown.endswith("1300)"))
        self.assertEqual(lab.text(), "Footprint (" + LONG + ")")
        self.assertEqual(lab._copied(), lab.text())
        lab.setGeometry(0, 0, 900, 40)
        QApplication.processEvents()
        self.assertEqual(label_shows(lab), lab.text())       # (whole again when it fits)
        box.close()


def label_shows(lab):
    """What the label shows (its own text() gives the whole text)."""
    from PySide6.QtWidgets import QLabel
    return QLabel.text(lab)


if __name__ == "__main__":
    unittest.main()
