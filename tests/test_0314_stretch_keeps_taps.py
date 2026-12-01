"""A wire stretched by a moved symbol keeps clear of the pins on the way even when another
wire's end sits on its middle (a tap): its way clear comes back in at that end, so the tap
keeps its wire (the battery, 0.31.3, seed 566: step 31, Distribute objects moved a fuse
across another, and step 352, Scoot moved a terminal past a resistor's pin; each wire had
another wire's end on its middle, every way clear in at the wire's corners left it, and the
wire was stretched straight through the pins, two circuits made one)."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M


class StretchKeepsTapsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, a1, tag, angle=0.0):
        """A relay coil with its pin A1 at a1."""
        d = self.win.library.get("symbol", "Relay coil")
        q = dict(M.Insert("Relay coil", (0.0, 0.0), angle, 1.0, False, {}, d,
                          0.1).pin_points())["A1"]
        with self.p.edit("part") as ed:
            e = ed.add(self.s, M.Insert("Relay coil", (a1[0] - q[0], a1[1] - q[1]), angle,
                                        1.0, False, {"TAG": tag}, d, 0.1))
        return e.id

    def through(self):
        """{(tag, pin)} of the pins a wire passes anywhere but its ends."""
        out = set()
        for e in self.s.inserts():
            for n, q in e.pin_points():
                for w in self.s.wires():
                    if w.touches(q) and not any(G.dist(q, x) < 1e-6
                                                for x in (w.points[0], w.points[-1])):
                        out.add((e.attrs.get("TAG"), n))
        return out

    def test_a_tapped_wire_stretched_across_a_symbol(self):
        self.place((5.0, 4.0), "CR1")               # (both its pins on y = 4)
        cr2 = self.place((6.5, 4.0), "CR2", 90.0)   # (only its A1 on y = 4)
        with self.p.edit("wires") as ed:
            wid = ed.add(self.s, M.Wire([[6.5, 4.0], [9.0, 4.0]])).id
            ed.add(self.s, M.Wire([[8.0, 4.0], [8.0, 5.0]]))    # (the tap)
        self.assertEqual(self.through(), set())
        self.v.set_selection({cr2})
        self.v.run(C.MoveCmd)
        self.v.input_text("0,0")
        self.v.input_text("@-3.5,0")
        self.assertIsNone(self.v.cmd)
        w = self.s.entities[wid]
        a1 = dict(self.s.entities[cr2].pin_points())["A1"]
        self.assertEqual({tuple(w.points[0]), tuple(w.points[-1])},
                         {tuple(a1), (9.0, 4.0)}, w.points)
        self.assertEqual(self.through(), set(), w.points)
        self.assertTrue(w.touches((8.0, 4.0)), w.points)        # (the tap keeps its wire)
        self.assertTrue(all(abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9
                            for a, b in zip(w.points, w.points[1:])), w.points)


if __name__ == "__main__":
    unittest.main()
