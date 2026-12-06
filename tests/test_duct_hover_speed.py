"""The owner, Dec 5 2026: the panel was laggy "browsing over wire duct" (two 1.57" ducts side
by side). A. a duct, rail or other drawn-in-pieces object measures only the pieces that can be
nearest (Composite.distance), with the same answer as measuring them all; B. going back to
what was lit just before reuses its lit picture instead of lighting it again."""
import random
import unittest

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from tests.util import APP, window

from kanzonascad import model as M

W = 1.57


class DistanceTest(unittest.TestCase):
    def objects(self):
        return [M.Duct((2, 1), (2, 31), "", W, 3.0, attrs={"HATCH": "1"}),
                M.Duct((3.57, 1), (3.57, 31), "", W, 3.0),
                M.Duct((1, 1), (9, 7), "", 2.0, 3.0),
                M.Rail((1, 5), (20, 5), "35x7.5", 1.38),
                M.Dimension((1, 1), (6, 1), (3, 2))]

    def test_same_as_measuring_every_piece(self):
        rnd = random.Random(5)
        for e in self.objects():
            bb = e.bbox()
            for _ in range(300):
                p = (rnd.uniform(bb[0] - 2, bb[2] + 2), rnd.uniform(bb[1] - 2, bb[3] + 2))
                want = min(q.distance(p) for q in e.parts())
                self.assertAlmostEqual(e.distance(p), want, places=12)

    def test_a_long_duct_measures_few_pieces(self):
        duct = M.Duct((2, 1), (2, 31), "", W, 3.0, attrs={"HATCH": "1"})
        pieces = len(duct.parts())
        self.assertGreater(pieces, 150)
        counted = []
        was = M.Polyline.distance, M.Line.distance

        def poly(e, p):
            counted.append(e)
            return was[0](e, p)

        def line(e, p):
            counted.append(e)
            return was[1](e, p)
        M.Polyline.distance, M.Line.distance = poly, line
        try:
            for y in (2.0, 9.3, 16.0, 24.7, 30.1):
                del counted[:]
                duct.distance((2.3, y))
                # (the pieces near it, not all of its slots and hatch lines)
                self.assertLess(len(counted), pieces // 4, y)
        finally:
            M.Polyline.distance, M.Line.distance = was


class LitPictureTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("Duct") as ed:
            self.a = ed.add(self.s, M.Duct((2 + W / 2, 1), (2 + W / 2, 31), "", W, 3.0))
            self.b = ed.add(self.s, M.Duct((2 + 1.5 * W, 1), (2 + 1.5 * W, 31), "", W, 3.0))
        self.v.resize(1200, 900)
        self.v.zoom("extents")
        APP.processEvents()
        self.v.repaint()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def move(self, q):
        pos = QPointF(self.v.to_screen(q))
        APP.sendEvent(self.v, QMouseEvent(QEvent.MouseMove, pos, self.v.mapToGlobal(pos),
                                          Qt.NoButton, Qt.NoButton, Qt.NoModifier))
        self.v.repaint()

    def test_back_and_forth_lights_each_once(self):
        lit = []
        was = self.v._paint_lit

        def paint_lit(p):
            lit.append(self.v._hover.id if self.v._hover is not None else None)
            return was(p)
        self.v._paint_lit = paint_lit
        # (on each duct's edge, 0.02" in from the side away from the other)
        on_a, on_b = (2.02, 10.0), (2 + 2 * W - 0.02, 10.0)
        for _ in range(4):
            self.move(on_a)
            self.assertEqual(self.v._hover.id, self.a.id)
            self.move(on_b)
            self.assertEqual(self.v._hover.id, self.b.id)
        self.assertEqual(sorted(lit), sorted([self.a.id, self.b.id]), lit)

    def test_an_edit_lights_it_again(self):
        self.move((2.02, 10.0))
        self.assertEqual(self.v._hover.id, self.a.id)
        with self.p.edit("Move") as ed:
            ed.change(self.s, self.s.entities[self.a.id].moved(0.0, 0.5))
        lit = []
        was = self.v._paint_lit

        def paint_lit(p):
            lit.append(1)
            return was(p)
        self.v._paint_lit = paint_lit
        self.move((2.02, 10.0))
        self.assertEqual(lit, [1])      # (not the picture from before the edit)


if __name__ == "__main__":
    unittest.main()
