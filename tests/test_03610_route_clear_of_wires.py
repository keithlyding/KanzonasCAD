"""A wire routed around a symbol keeps clear of the wires already there: none laid along
another, turning or ending on one (the battery, seed 9507, step 34: three wires drawn from a
PLC module's points out its far side went round it in one channel, one on another, joining
O:7/1 and O:7/4)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M


def _overlap(a, b):
    """Length two wires share, leg by leg (straight across or up and down)."""
    got = 0.0
    for p0, p1 in zip(a.points, a.points[1:]):
        for q0, q1 in zip(b.points, b.points[1:]):
            if abs(p0[1] - p1[1]) < 1e-9 and abs(q0[1] - q1[1]) < 1e-9 and \
                    abs(p0[1] - q0[1]) < 1e-9:
                lo = max(min(p0[0], p1[0]), min(q0[0], q1[0]))
                hi = min(max(p0[0], p1[0]), max(q0[0], q1[0]))
                got += max(hi - lo, 0.0)
            elif abs(p0[0] - p1[0]) < 1e-9 and abs(q0[0] - q1[0]) < 1e-9 and \
                    abs(p0[0] - q0[0]) < 1e-9:
                lo = max(min(p0[1], p1[1]), min(q0[1], q1[1]))
                hi = min(max(p0[1], p1[1]), max(q0[1], q1[1]))
                got += max(hi - lo, 0.0)
    return got


class RouteClearOfWiresTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.s, self.p = v.sheet(), v.project
        pins = [{"name": str(i + 1), "pos": (3.0, 0.5 + 0.5 * i)} for i in range(6)]
        d = M.BlockDef("My module", "symbol", [M.Polyline([(0, 0), (3, 0), (3, 3.5), (0, 3.5)],
                                                          True)],
                       pins, (1.5, 3.7), 0.1, "", "", "device", "", "PLC")
        v.run(C.InsertCmd, d, {})
        v.cmd.hold = len(v.cmd.holds) - 1
        type_in(v, "10,10")
        while v.cmd is not None:
            v.cmd.enter()
        self.mod = self.s.inserts()[0]

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def test_wires_out_the_far_side_each_take_their_own_channel(self):
        pins = dict(self.mod.pin_points())
        # (each to its own spot out the far side, clear of the others' routes: a click on one
        # would be a tap, as it should)
        for n, dx in (("2", 5.0), ("4", 5.5), ("5", 6.0)):
            q = pins[n]
            self.v.run(C.WireCmd)
            type_in(self.v, "%r,%r" % q)
            type_in(self.v, "%r,%r" % (q[0] - dx, q[1]))
            while self.v.cmd is not None:
                self.v.cmd.enter()
        ws = self.s.wires()
        self.assertEqual(len(ws), 3)
        for w in ws:
            self.assertGreater(len(w.points), 2)             # (round the module)
        for i, a in enumerate(ws):
            for b in ws[i + 1:]:
                self.assertAlmostEqual(_overlap(a, b), 0.0, msg="%s along %s" % (
                    a.points, b.points))
                for q in a.points:
                    self.assertFalse(b.touches(q, 1e-6), "%s on %s" % (q, b.points))
                for q in b.points:
                    self.assertFalse(a.touches(q, 1e-6), "%s on %s" % (q, a.points))
        self.assertTrue(all(G.dist(w.points[0], pins[n]) < 1e-9
                            for w, n in zip(ws, ("2", "4", "5"))))


if __name__ == "__main__":
    unittest.main()
