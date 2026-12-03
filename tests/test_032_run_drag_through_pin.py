"""A run of wire dragged sideways never leaves a leg through a pin (the sweep, 0.32, seeds 5903
and 5909: runs dragged far, the jog from a wire's end on a terminal ran on through the
terminal's other pin, two circuits made one). The legs take a way clear of pins when one is
found; when none is, the drag is refused, the wire left as it was, saying why."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class RunDragThroughPinTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library
        with self.p.edit("parts") as ed:
            # a fuse, its pin 2 at (10.25, 5); a terminal below it, its pin 1 at (10.25, 4),
            # where the jog from the fuse's pin to the run's new place goes
            ed.add(self.s, M.Insert("Fuse", (10.0, 5.0), 0.0, 1.0, False, {},
                                    lib.get("symbol", "Fuse"), 0.1))
            self.t = ed.add(self.s, M.Insert("Terminal (IEC)", (10.28125, 4.0), 0.0, 1.0,
                                             False, {}, lib.get("symbol", "Terminal (IEC)"),
                                             0.1))
        with self.p.edit("wires") as ed:
            self.w = ed.add(self.s, M.Wire([(10.25, 5.0), (12.0, 5.0)]))
            ed.add(self.s, M.Wire([(12.0, 5.0), (12.0, 8.0)]))
        self.pin = dict(self.t.pin_points())["1"]
        self.assertEqual(self.pin, (10.25, 4.0))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def drag(self):
        said = []
        self.v.message = lambda m, *a: said.append(m)
        self.v.set_selection(set())
        self.v.run(C.GripCmd, self.w, len(self.w.points) + 0)
        self.v.input_text("11,3")
        while self.v.cmd is not None:
            self.v.cmd.cancel()
        return said

    def test_refused_when_no_way_round_is_found(self):
        steps = len(self.p.undo_stack)
        real = C._drags_clear
        C._drags_clear = lambda *a, **k: None          # (as when no way round is found)
        try:
            said = self.drag()
        finally:
            C._drags_clear = real
        self.assertEqual(self.s.entities[self.w.id].points, self.w.points)
        self.assertEqual(len(self.p.undo_stack), steps)
        self.assertFalse(any(x.touches(self.pin) for x in self.s.wires()))
        self.assertTrue(any("pass through pin 1" in m for m in said), said)

    def test_a_leg_goes_round_the_pin(self):
        self.drag()
        self.assertFalse(any(x.touches(self.pin) for x in self.s.wires()),
                         "a leg runs through the terminal's pin")


if __name__ == "__main__":
    unittest.main()
