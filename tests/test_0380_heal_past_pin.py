"""A symbol moved off its wires joins them back up only where no other symbol's pin lies
between its pins: joined there, the wire would run through that pin, wired to it on the way.
The sweep, 0.38, seed 11112, step 1838: a terminal sitting over a motor's pin moved away,
and its two wires were joined through the motor's pin."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class HealPastPinTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        term, coil = lib.get("symbol", "Terminal"), lib.get("symbol", "Relay coil")
        with self.p.edit("drawing") as ed:
            ed.block(term)
            ed.block(coil)
            self.term = ed.add(self.s, M.Insert(term.name, (5.0, 5.0), 0.0, 1.0, False, {},
                                                self.p.blocks[term.name], 0.1))
        pins = [q for _n, q in self.s.entities[self.term.id].pin_points()]
        self.assertEqual(len(pins), 2)
        self.left, self.right = sorted(pins)
        self.assertAlmostEqual(self.left[1], self.right[1])
        with self.p.edit("wires") as ed:
            ed.add(self.s, M.Wire([(4.0, self.left[1]), self.left]))
            ed.add(self.s, M.Wire([self.right, (6.0, self.right[1])]))
            # (a wire below to drop the terminal on: dropped on a wire, a symbol leaves its
            # own wires, and they are joined back up)
            ed.add(self.s, M.Wire([(3.0, 3.0), (7.0, 3.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def move_terminal_down(self):
        self.v.set_selection({self.term.id})
        self.v.run(C.MoveCmd)
        self.v.input_text("5,5")
        self.v.input_text("5,3")
        self.assertIsNone(self.v.cmd)
        return sorted(tuple(map(tuple, w.points)) for w in self.s.wires()
                      if all(abs(q[1] - 3.0) > 1e-6 for q in w.points))

    def coil_pin_between(self):
        """A relay coil standing up, its lower pin between the terminal's two pins."""
        coil = self.p.blocks["Relay coil"]
        mid = ((self.left[0] + self.right[0]) / 2, self.left[1])
        with self.p.edit("coil") as ed:
            c = ed.add(self.s, M.Insert(coil.name, (0.0, 0.0), 90.0, 1.0, False, {}, coil, 0.1))
        low = min((q for _n, q in self.s.entities[c.id].pin_points()), key=lambda q: q[1])
        with self.p.edit("coil place") as ed:
            ed.change(self.s, self.s.entities[c.id].moved(mid[0] - low[0], mid[1] - low[1]))
        return mid

    def test_wires_joined_back_with_nothing_between(self):
        self.assertEqual(self.move_terminal_down(), [((4.0, self.left[1]), (6.0, self.left[1]))])

    def test_wires_left_apart_round_another_symbols_pin(self):
        mid = self.coil_pin_between()
        got = self.move_terminal_down()
        self.assertEqual(len(got), 2, got)
        for pts in got:
            self.assertFalse(min(pts[0][0], pts[-1][0]) < mid[0] < max(pts[0][0], pts[-1][0]),
                             "a wire runs through the coil's pin: %s" % (pts,))


if __name__ == "__main__":
    unittest.main()
