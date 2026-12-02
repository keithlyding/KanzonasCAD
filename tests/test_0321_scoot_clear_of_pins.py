"""Scoot with everything attached: a wire leaving the branch, its end and the run beside it
slid with it, keeps clear of the pins it would cross, as with Move and Stretch (the battery,
seed 603, step 864: a pushbutton contact scooted up, its wire's first run slid onto a
terminal's two pins, wiring it in)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class ScootClearOfPinsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library

        def put(ed, name, at, tag):
            return ed.add(self.s, M.Insert(name, at, 0.0, 1.0, False, {"TAG": tag},
                                           lib.get("symbol", name), 0.1))
        with self.p.edit("parts") as ed:
            self.pb = put(ed, "Pushbutton contact NC", (8.5, 8.75), "PB1")
            self.tb = put(ed, "Terminal", (3.78125, 9.25), "TB1")
        q = dict(self.s.entities[self.pb.id].pin_points())["1"]
        self.assertEqual(q, (8.25, 8.75))
        with self.p.edit("wire") as ed:
            self.w = ed.add(self.s, M.Wire([q, (-2.5, 8.75), (-2.5, 12.0)]))
            # (its far end on another wire's middle: it stays, the wire stretches)
            ed.add(self.s, M.Wire([(-4.0, 12.0), (0.0, 12.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_wire_goes_round_the_terminal(self):
        from tests import battery_checks as BC
        self.v.set_selection({self.pb.id})
        self.v.run(C.ScootCmd)
        x, y = self.s.entities[self.pb.id].pos
        type_in(self.v, "%r,%r" % (x, y), "%r,%r" % (x, y + 0.5))
        self.assertIsNone(self.v.cmd)
        self.assertEqual(self.s.entities[self.pb.id].pos, (8.5, 9.25))
        w = self.s.entities[self.w.id]
        self.assertEqual(tuple(w.points[0]), (8.25, 9.25))
        for n, q in self.s.entities[self.tb.id].pin_points():
            self.assertFalse(w.touches(q), (n, w.points))
        self.assertEqual(BC.stretched_clear_of_pins(self.p, self.p.undo_stack[-1], drag=True),
                         1)


if __name__ == "__main__":
    unittest.main()
