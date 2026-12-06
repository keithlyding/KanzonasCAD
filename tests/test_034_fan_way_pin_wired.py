"""Fan in/out from a port with one pin wired already, the cable's point about as far off one
way as the other (the long battery, 0.34, seed 8212): the markers stood in a column facing the
way worked out from all the port's pins, and the lines from them were drawn the way worked out
again from the free pins alone; their middle moved, the way flipped, and the lines ran up
from markers facing right, back past them. Both now go the one way."""
import unittest

from tests.util import APP, window, type_in
from tests.test_0321_fan_from_pins import m12_master

from kanzonascad import commands as C
from kanzonascad import fans
from kanzonascad import model as M


class FanWayPinWiredTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_the_lines_go_the_way_the_markers_face(self):
        with self.p.edit("master") as ed:
            d = M.ensure_block(ed, self.p, m12_master(center_pin=True))
            e = ed.add(self.s, M.Insert(d.name, (10.0, 10.0), 0.0, 1.0, False,
                                        {"TAG": "IOL1"}, d))
        pins = e.pin_points()[:5]
        mid = pins[4][1]                    # (pin 5, the port's middle)
        a = pins[0][1]                      # (pin 1, top left: a wire on it, out up and left)
        with self.p.edit("a wire on pin 1") as ed:
            ed.add(self.s, M.Wire([a, (a[0] - 0.3, a[1] + 0.3)]))
        # (2" right, 1.98" up from the port's middle: right of it; from the four free pins'
        # middle, 1.975" right and 2.005" up)
        q = (mid[0] + 2.0, mid[1] + 1.98)
        before = set(self.s.entities)
        self.v.set_selection(set())
        self.v.run(C.FanCmd)
        self.assertTrue(self.v.cmd.select_click(pins[1][1]))
        self.v.cmd.enter()
        type_in(self.v, "%r,%r" % q)
        type_in(self.v, "W7")
        self.assertIsNone(self.v.cmd)
        new = [x for i, x in self.s.entities.items() if i not in before]
        ms = [m.pin_points()[0][1] for m in new if fans.is_marker(m)]
        self.assertEqual(len(ms), 4)
        self.assertEqual(len({round(m[0], 9) for m in ms}), 1, "markers not in a column "
                         "facing right")
        lines = [x for x in new if isinstance(x, M.Polyline) and not isinstance(x, M.Wire)]
        self.assertEqual(len(lines), 4, "not routed")
        for ln in lines:
            for i, (p0, p1) in enumerate(zip(ln.points, ln.points[1:])):
                da, db = p1[0] - p0[0], p1[1] - p0[1]
                last = i == len(ln.points) - 2
                self.assertGreater(da, -1e-9, "a line goes back: %r" % (ln.points,))
                self.assertTrue(abs(db) < 1e-9 or abs(abs(db) - da) < 1e-9 or
                                (last and abs(da) < 1e-9),
                                "a line neither right, at 45 degrees nor square into the "
                                "point: %r" % (ln.points,))


if __name__ == "__main__":
    unittest.main()
