"""A wire routed around symbols stays on the grid of the drawing it passes (the long battery,
0.34, seed 8104: a terminal turned 180 degrees 16,000" away, its wire routed back past its
neighbors, which were off the sheet's grid by a circuit copied by an odd base point; the run
went along the sheet's grid, 0.0041" beside their pins, and a part later moved there had its
pins a hair from it)."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wires

OFF = 0.245949720671            # (the battery's drawing: 0.0041" off the 1/8" grid)


class RouteAroundOffGridTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, name, at):
        before = set(self.s.entities)
        self.v.run(C.InsertCmd, self.win.library.get("symbol", name), {})
        self.v.input_text("%r,%r" % at)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in self.s.entities.items()
                if i not in before and isinstance(e, M.Insert)][0]

    def test_runs_on_the_grid_of_the_symbols_passed(self):
        coil = self.place("Relay coil", (10 + OFF, 10.0))
        pins = [q for _n, q in coil.pin_points()]
        bb = wires.body_box(coil)
        # (from under it to over it, straight up through it: it must go round, up its side)
        a = (10.5, bb[1] - 1.0)
        b = (10.5, bb[3] + 1.0)
        got = wires.route_around(self.s, a, b, [a, b])
        self.assertGreater(len(got), 2, "it didn't go round")
        self.assertTrue(any(abs(q[0] - 10.5) > 0.1 for q in got), got)
        g = 0.125
        for q in got[1:-1]:                 # (its corners: on the coil's grid)
            for c, ref in ((q[0], pins[0][0]), (q[1], pins[0][1])):
                n = (c - ref) / g
                self.assertAlmostEqual(n, round(n), 6, "a corner %r off the coil's grid" % (q,))
        for p0, p1 in zip(got, got[1:]):    # (each piece straight across or up and down)
            self.assertTrue(p0[0] == p1[0] or p0[1] == p1[1], (p0, p1))


if __name__ == "__main__":
    unittest.main()
