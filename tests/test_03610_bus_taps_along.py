"""A bus started off wires side by side never lies along one of those wires (the sweep,
0.36.10, seed 9611, step 493: from two wires 2" apart, a click on the other one drew a single
wire up to it and along it, two wires drawn as one; a bus may run along its own pin's lead,
but the wire it taps is no lead of its own)."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class BusTapsAlongTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("wires") as ed:
            ed.add(self.s, M.Wire([(0.0, 0.0), (10.0, 0.0)]))
            ed.add(self.s, M.Wire([(0.0, 2.0), (10.0, 2.0)]))
        self.said = []
        self.v.messaged.connect(self.said.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def bus(self, *clicks):
        before = set(self.s.entities)
        self.v.run(C.BusCmd)
        for t in clicks:
            if self.v.cmd is not None:
                self.v.input_text(t)
        if self.v.cmd is not None:
            self.v.cmd.enter()
        if self.v.cmd is not None:
            self.v.cancel()
        return [e.points for i, e in self.s.entities.items()
                if i not in before and isinstance(e, M.Wire)]

    def test_clicked_on_the_other_wire_refused(self):
        self.assertEqual(self.bus("5,0", "8,2"), [])
        self.assertTrue(any("would lie along wire" in t for t in self.said), self.said)

    def test_away_from_them_one_off_each(self):
        got = self.bus("5,0", "5,6")
        self.assertEqual(sorted(q[0][1] for q in got), [0.0, 2.0])


if __name__ == "__main__":
    unittest.main()
