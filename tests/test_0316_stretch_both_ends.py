"""Stretch: a wire with both ends in the window and its middle out of it is stretched, not
moved whole, so it is kept clear of the pins its end slides along (the build's battery, seed
577, step 641: the window's edge on a reactor's three pins, a wire from its T3 out to the
right and back to a drive inside the window; both ends moved down 1", the same way, so the
wire was taken for one moved whole and its end slid down through T2 onto T1)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M


class StretchBothEndsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        d = self.win.library.get("symbol", "Reactor 3-pole")
        with self.p.edit("parts") as ed:
            self.r = ed.add(self.s, M.Insert(d.name, (10.0, 10.0), 180.0, 1.0, False,
                                             {"TAG": "R1"}, d, 0.1))
        pins = dict(self.s.entities[self.r.id].pin_points())
        self.t = sorted((pins[n] for n in ("T1", "T2", "T3")), key=lambda q: q[1])
        x, y3 = self.t[-1]
        self.assertTrue(all(abs(q[0] - x) < 1e-9 for q in self.t))     # (a column of pins)
        # (turned round: its body to the right of its T pins, out of the window, as there)
        self.assertGreater(self.r.bbox()[2], x + 0.1)
        # out from the top pin, round far to the right, back to a point left of the pins
        with self.p.edit("wire") as ed:
            self.w = ed.add(self.s, M.Wire([(x, y3), (x, y3 + 1.0), (x + 20.0, y3 + 1.0),
                                            (x + 20.0, y3 + 0.625), (x - 1.0, y3 + 0.625),
                                            (x - 1.0, y3 + 0.5)]))
        self.x = x

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_end_slid_along_the_pins_goes_round(self):
        x, (t1, t2, t3) = self.x, self.t
        drop = t3[1] - t1[1]
        self.v.run(C.StretchCmd)
        type_in(self.v, "%r,%r" % (x - 5.0, t1[1] - 2.0), "%r,%r" % (x, t3[1] + 3.0),
                "%r,%r" % t3, "%r,%r" % (t3[0], t3[1] - drop))
        self.v.cancel()
        w = self.s.entities[self.w.id]
        self.assertEqual(tuple(w.points[0]), tuple(t1))         # (its end where it was put)
        # (not through T2 on the way: wired to it, a third phase)
        self.assertFalse(any(G.dist_to_segment(t2, a, b) < 1e-6
                             for a, b in zip(w.points, w.points[1:])), w.points)
        self.assertGreater(len(w.points), 2)


if __name__ == "__main__":
    unittest.main()
