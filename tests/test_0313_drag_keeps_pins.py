"""A run of wire dragged sideways makes the runs beside it longer or shorter. A pin on a run
beside it that the drag makes longer keeps its wire, even when that run's new length passes
other pins and its leg takes a way round them (the battery, 0.31.2, seed 563, step 717: wire
35's run dragged far to the right; the bottom run beside it, with a contact's pin on it, would
have passed two breaker pins, so its leg went round below them, back in at the wire's far
corner, past the contact's pin, which lost its wire). What the wire met at an end dragged
away is left, though."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M


class DragKeepsPinsTest(unittest.TestCase):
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
        return dict(self.s.entities[e.id].pin_points())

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

    def test_a_pin_on_the_run_made_longer_keeps_its_wire(self):
        cr1 = self.place((2.5, 4.0), "CR1", 90.0)   # (on the bottom run's middle)
        self.place((5.0, 4.0), "CR2")               # (in the way of that run made longer)
        self.place((5.0, 4.25), "CR3")              # (and of the top one)
        with self.p.edit("wire") as ed:
            wid = ed.add(self.s, M.Wire([[3.0, 4.25], [3.25, 4.25], [3.25, 4.0],
                                         [2.0, 4.0], [2.0, 4.25]])).id
        self.assertEqual(self.through(), {("CR1", "A1")})
        w = self.s.entities[wid]
        self.v.run(C.GripCmd, w, len(w.points) + 1)     # (the run up at x = 3.25)
        type_in(self.v, "8,4.1")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        got = self.s.entities[wid].points
        self.assertTrue(any(abs(a[0] - 8.0) < 1e-9 and abs(b[0] - 8.0) < 1e-9
                            for a, b in zip(got, got[1:])), got)
        self.assertTrue(self.s.entities[wid].touches(cr1["A1"]), got)
        self.assertEqual(self.through(), {("CR1", "A1")}, got)

    def test_an_end_dragged_off_its_pin_leaves_it(self):
        # (what the wire met at the end dragged isn't held to: an end dragged along its line
        # off the pin it was on, on past another, takes a way clear of both, the battery, seed
        # 563, steps 499 and 634, with the keeping above first written for every end)
        cr1 = self.place((5.0, 4.0), "CR1")         # (A1 at 5.0, A2 at 5.5, along y = 4)
        with self.p.edit("wire") as ed:
            wid = ed.add(self.s, M.Wire([[5.0, 4.0], [4.0, 4.0]])).id
        w = self.s.entities[wid]
        self.v.run(C.GripCmd, w, 0)
        type_in(self.v, "6,4")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        got = self.s.entities[wid].points
        self.assertEqual((tuple(got[0]), tuple(got[-1])), ((6.0, 4.0), (4.0, 4.0)))
        self.assertFalse(self.s.entities[wid].touches(cr1["A2"]), got)
        self.assertEqual(self.through(), set(), got)


if __name__ == "__main__":
    unittest.main()
