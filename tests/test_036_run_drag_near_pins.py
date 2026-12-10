"""A run of wire dragged sideways makes the run beside it longer. When that longer run would
pass just short of a pin (nearer than a wire end is pulled onto one, so it looks joined and
isn't), its leg takes a way clear of the pins, as it does for a run through a pin (the long
battery, 0.36, seed 7952, step 2738: a run at y = 23.9094 stretched across an IO-Link master,
0.0094" from two of its pins and the wires' ends on them)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M
from kanzonascad import wires as W


class RunDragNearPinsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def near(self, wid):
        """The pins wire wid passes just short of (nearer than PULL, not on it)."""
        w = self.s.entities[wid]
        return [(e.attrs.get("TAG"), n) for e in self.s.inserts() for n, q in e.pin_points()
                if W.TOL < min(G.dist_to_segment(q, a, b)
                               for a, b in zip(w.points, w.points[1:])) < W.PULL]

    def test_a_longer_run_keeps_clear_of_pins_it_would_nearly_touch(self):
        d = self.win.library.get("symbol", "Relay coil")
        q = dict(M.Insert("Relay coil", (0.0, 0.0), 0.0, 1.0, False, {}, d,
                          0.1).pin_points())["A1"]
        with self.p.edit("part") as ed:
            ed.add(self.s, M.Insert("Relay coil", (5.0 - q[0], 4.0 - q[1]), 0.0, 1.0, False,
                                    {"TAG": "CR1"}, d, 0.1))
            wid = ed.add(self.s, M.Wire([[9.0, 4.5], [9.0, 4.0094], [8.5, 4.0094],
                                         [8.5, 3.5]])).id
        self.assertEqual(self.near(wid), [])
        w = self.s.entities[wid]
        self.v.run(C.GripCmd, w, len(w.points) + 0)     # (the run up at x = 9)
        type_in(self.v, "2,4.25")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        got = self.s.entities[wid].points
        self.assertTrue(any(abs(a[0] - 2.0) < 1e-9 and abs(b[0] - 2.0) < 1e-9
                            for a, b in zip(got, got[1:])), got)
        self.assertEqual(self.near(wid), [], got)


if __name__ == "__main__":
    unittest.main()
