"""Bus in open space: V or H says which way it runs (the owner, Dec 11 2026: "For bus wiring
starting from nowhere, I want to be able to specify whether it runs vertically or
horizontally"). The first click alone set it, by whichever way the pointer was farther."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class BusVerticalHorizontalTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def bus(self, *items):
        self.v.run(C.BusCmd)
        type_in(self.v, *items)
        if self.v.cmd is not None:
            self.v.enter()
        ws = sorted(self.s.wires(), key=lambda w: (w.points[0][0], -w.points[0][1]))
        self.assertEqual(len(ws), 3)
        return ws

    def test_vertical_before_the_start(self):
        # (a click farther across than down: across first, but V says down first)
        ws = self.bus("V", "20,40", "30,36")
        for w in ws:
            a, b = w.points[0], w.points[1]
            self.assertAlmostEqual(a[0], b[0], msg=w.points)       # (its first leg upright)
        # (side by side across, wire 1 on the left)
        xs = [w.points[0][0] for w in ws]
        self.assertEqual(xs, sorted(xs))
        self.assertGreater(xs[1] - xs[0], 0.1)

    def test_horizontal_after_a_click(self):
        ws = self.bus("20,40", "20,30", "H", "22,20")
        for w in ws:
            self.assertAlmostEqual(w.points[1][1], w.points[2][1], msg=w.points)

    def test_straight_vertical(self):
        ws = self.bus("S", "V", "20,40", "30,36")
        for w in ws:
            self.assertEqual(len(w.points), 2, w.points)
            self.assertAlmostEqual(w.points[0][0], w.points[1][0], msg=w.points)
        self.v.run(C.BusCmd)
        type_in(self.v, "S")                     # (Straight off again for other tests)
        self.v.cancel()

    def test_without_v_the_pointer_says(self):
        ws = self.bus("20,40", "30,36")
        self.assertTrue(all(abs(w.points[0][1] - w.points[1][1]) < 1e-9 for w in ws))
        self.assertTrue(all(isinstance(w, M.Wire) for w in ws))


if __name__ == "__main__":
    unittest.main()
