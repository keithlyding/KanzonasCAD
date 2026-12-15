"""A text set at its bottom snaps to its insertion point, which lies a descent below its
letters (the long battery, 0.38, seed 9943: a 2" text F4, bottom-set, its insertion point 0.6"
below its box; the spatial index never found it, zoomed in, to snap to)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M


class TextBottomSnapTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_its_box_holds_its_insertion_point(self):
        for valign in ("baseline", "bottom", "middle", "top"):
            t = M.Text((11.25, 8.05), "F4", 2.0, 30.0, valign=valign)
            x0, y0, x1, y1 = t.bbox()
            self.assertTrue(x0 <= 11.25 <= x1 and y0 <= 8.05 <= y1, (valign, t.bbox()))

    def test_snapped_to_zoomed_in(self):
        with self.p.edit("text") as ed:
            ed.add(self.s, M.Text((11.25, 8.05), "F4", 2.0, valign="bottom"))
        self.v.scale = 200.0
        self.assertEqual(self.v.object_snap((11.2375, 8.0562), {"insert"}),
                         ("insert", (11.25, 8.05)))


if __name__ == "__main__":
    unittest.main()
