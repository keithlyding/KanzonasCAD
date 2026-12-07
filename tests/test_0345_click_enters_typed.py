"""A click with something typed on the command line and not entered enters it, a distance
toward the click (the owner, Dec 7 2026: "When trying to insert a linear dimension, I type in
0.5 and then click and the measurement goes away and doesn't stay": the click took the point
clicked and the 0.5 was thrown away)."""
import unittest

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent

from tests.util import APP, window
from tests.test_app import click

from kanzonascad import commands as C
from kanzonascad import geometry as G


class ClickEntersTypedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.snap_on = self.v.osnap_on = self.v.polar_on = False
        self.v.ortho_on = True

    def tearDown(self):
        self.v.project.saved_at = len(self.v.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def move(self, world):
        pos = self.v.to_screen(world)
        APP.sendEvent(self.v, QMouseEvent(QEvent.MouseMove, pos, self.v.mapToGlobal(pos),
                                          Qt.NoButton, Qt.NoButton, Qt.NoModifier))

    def keys(self, text):
        for ch in text:
            APP.sendEvent(self.v, QKeyEvent(QEvent.KeyPress, 0, Qt.NoModifier, ch))

    def dims(self):
        return [e for e in self.v.sheet().entities.values() if e.kind == "dimension"]

    def test_a_dimension_takes_the_typed_distance(self):
        self.v.run(C.DimLinearCmd)
        click(self.v, (5, 5))
        self.move((7, 5.02))
        self.keys("0.5")
        click(self.v, (7, 5.02))
        # (0.5 from the first point toward the click, Ortho on; the first point a click too,
        # so as near (5, 5) as the screen's pixels put it)
        a, b = self.v.cmd.pts[0], self.v.cmd.pts[-1]
        self.assertLess(G.dist(a, (5, 5)), 1e-9)
        self.assertLess(G.dist(b, (a[0] + 0.5, a[1])), 1e-9)
        self.assertEqual(self.win.cmdline.edit.text(), "")
        click(self.v, (6, 4))
        self.assertEqual([d.label() for d in self.dims()], ['0.50"'])

    def test_a_line_toward_the_click(self):
        self.v.run(C.LineCmd)
        click(self.v, (5, 5))
        self.move((5.03, 2))
        self.keys("2")
        click(self.v, (5.03, 2))
        self.v.enter()
        ln = [e for e in self.v.sheet().entities.values() if e.kind == "line"]
        self.assertEqual(len(ln), 1)
        self.assertLess(G.dist(ln[0].p2, (5, 3)), 1e-9)

    def test_a_right_click_enters_it(self):
        self.v.run(C.DimLinearCmd)
        click(self.v, (5, 5))
        self.move((7, 5.02))
        self.keys("1.25")
        click(self.v, (7, 5.02), button=Qt.RightButton)
        a, b = self.v.cmd.pts[0], self.v.cmd.pts[-1]
        self.assertLess(G.dist(b, (a[0] + 1.25, a[1])), 1e-9)

    def test_nothing_typed_a_click_is_its_point(self):
        self.v.run(C.DimLinearCmd)
        click(self.v, (5, 5))
        click(self.v, (7, 5.02))
        click(self.v, (6, 4))
        self.assertEqual([d.label() for d in self.dims()], ['2.00"'])


if __name__ == "__main__":
    unittest.main()
