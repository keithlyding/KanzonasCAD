"""A wire's end on a strip terminal's pin stretched straight on past it: the wire stays on the
pin and carries on (the owner, Dec 11 2026, a photo of TB1002 with 10005 coming down onto it:
"I tried stretching the wire that was already going to the tb. I would like to be able to go
through, so I can continue my bus to be able to tap wires off of it"). It used to take a way
round the terminal and leave it. The bus keeps its number and the wire leaving the terminal's
other side takes it and the terminal's (10005, 10005-22), as on a junction; a wire dragged on
across onto the terminal's other side still never shorts it."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M


class StretchThroughTerminalTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.p, self.s = v.project, v.sheet()
        # (these check the feeding wire's and the terminal's numbers, the default for new
        # projects from 0.34.4 to 0.36.11; new projects number jumpered terminals since)
        self.p.settings["terminal_numbers"] = "suffix"
        td = self.win.library.get("symbol", "Terminal")
        with self.p.edit("place") as ed:
            ed.block(td)
            self.t = ed.add(self.s, M.Insert(td.name, (5.0, 5.0), 0.0, 1.0, False,
                                             {"TAG": "TB1002", "TERM": "22"}, td))
        (_a, self.a), (_b, self.b) = sorted(self.s.entities[self.t.id].pin_points(),
                                            key=lambda np_: np_[1])
        with self.p.edit("wires") as ed:
            self.bus = ed.add(self.s, M.Wire([(self.a[0], 8.0), self.a]))
            self.out = ed.add(self.s, M.Wire([self.b, (self.b[0] + 4.0, self.b[1])]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def stretch(self, to):
        self.v.set_selection({self.bus.id})
        self.v.run(C.GripCmd, self.s.entities[self.bus.id], 1, [])
        type_in(self.v, "%r,%r" % to)
        return self.s.entities[self.bus.id]

    def test_straight_on_through_its_pin(self):
        n = len(self.p.undo_stack)
        got = self.stretch((self.a[0], 2.0))
        self.assertEqual([tuple(q) for q in got.points], [(self.a[0], 8.0), (self.a[0], 2.0)])
        self.assertTrue(got.touches(self.a))
        self.assertFalse(any(G.dist_to_segment(self.b, u, w) <= 1e-6
                             for u, w in zip(got.points, got.points[1:])))
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.p.undo()
        self.assertEqual([tuple(q) for q in self.s.entities[self.bus.id].points],
                         [(self.a[0], 8.0), tuple(self.a)])

    def test_the_bus_keeps_its_number(self):
        was = self.s.entities[self.bus.id].num
        self.assertEqual(self.s.entities[self.out.id].num, was + "-22")
        got = self.stretch((self.a[0], 2.0))
        self.assertEqual(got.num, was)
        self.assertEqual(self.s.entities[self.out.id].num, was + "-22")
        # (a tap off the bus below the terminal: numbered from the bus)
        with self.p.edit("tap") as ed:
            tap = ed.add(self.s, M.Wire([(self.a[0], 3.0), (self.a[0] - 2.0, 3.0)]))
        self.assertTrue(self.s.entities[tap.id].num.startswith(was + "-"))
        self.assertNotEqual(self.s.entities[tap.id].num, was + "-22")

    def test_across_onto_its_other_side_still_goes_round(self):
        # (an end on one side dragged on across the terminal: never both sides on one wire)
        with self.p.edit("wire from the left") as ed:
            ed.remove(self.s, self.bus.id)
            self.bus = ed.add(self.s, M.Wire([(self.a[0] - 3.0, self.a[1]), self.a]))
        got = self.stretch((self.b[0] + 1.0, self.b[1]))
        self.assertFalse(got.touches(self.a) and got.touches(self.b),
                         [tuple(q) for q in got.points])


if __name__ == "__main__":
    unittest.main()
