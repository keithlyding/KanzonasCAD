"""Scoot with everything attached never leaves a pin of a device that moves without its wire
(the sweep, 0.32, seed 5810): a terminal sat on the middle of a wire, uncut, both its pins on
it; the terminal moved with the branch, the wire only stretched at its end on the branch. The
stretched wire's new run happened to cross where the terminal's pin went, so the scoot looked
safe, then the wire was kept clear of the pins it crossed and the pin was left with no wire:
the motor came apart from its overload. Such a move is refused, saying why."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class ScootTerminalOnWireTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library
        with self.p.edit("parts") as ed:
            # a fuse, its pins 1 at (9.75, 5) and 2 at (10.25, 5); a terminal on the wire
            # from its pin 1, its pins at (9.46875, 5) and (9.53125, 5)
            self.f = ed.add(self.s, M.Insert("Fuse", (10.0, 5.0), 0.0, 1.0, False, {},
                                             lib.get("symbol", "Fuse"), 0.1))
            self.t = ed.add(self.s, M.Insert("Terminal (IEC)", (9.5, 5.0), 0.0, 1.0, False,
                                             {}, lib.get("symbol", "Terminal (IEC)"), 0.1))
        with self.p.edit("wires") as ed:
            # the wire from the fuse's pin 1 runs through the terminal's two pins to a
            # junction of two wires, one going on to the left and one up (it leaves the
            # branch there, and stays: only its end on the fuse moves, with a jog)
            ed.add(self.s, M.Wire([(9.25, 5.0), (8.5, 5.0)]))
            ed.add(self.s, M.Wire([(9.25, 5.0), (9.25, 6.0)]))
            ed.add(self.s, M.Wire([(9.75, 5.0), (9.25, 5.0)]))
            # from the fuse's pin 2 around to the terminal's pin 1: the terminal is part of
            # the branch, so it moves with the fuse
            ed.add(self.s, M.Wire([(10.25, 5.0), (10.5, 5.0), (10.5, 3.5), (9.46875, 3.5),
                                   (9.46875, 5.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def wired(self, q):
        return any(w.touches(q) for w in self.s.wires())

    def test_no_pin_left_without_its_wire(self):
        pins = [q for _n, q in self.t.pin_points()]
        self.assertTrue(all(self.wired(q) for q in pins))
        said = []
        self.v.message = lambda m, *a: said.append(m)
        steps = len(self.p.undo_stack)
        self.v.set_selection({self.f.id})
        self.v.run(C.ScootCmd)
        type_in(self.v, "10,5", "10,4.5")
        t = self.s.entities[self.t.id]
        if abs(t.pos[1] - self.t.pos[1]) > 1e-9:
            for _n, q in t.pin_points():
                self.assertTrue(self.wired(q), "the terminal's pin %s lost its wire" % _n)
        else:
            self.assertEqual(len(self.p.undo_stack), steps)          # (nothing moved)
            self.assertTrue(any("come off a pin" in m for m in said), said)


if __name__ == "__main__":
    unittest.main()
