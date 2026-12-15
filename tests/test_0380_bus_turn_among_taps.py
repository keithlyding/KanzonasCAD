"""A bus started (or ended) on wires side by side doesn't turn among them (the long battery,
0.38, seed 10011, step 911: off four wires 2" apart, its corner 2" from the middle one, the
wires doubled back past each other and wire 2 started off its own wire, joined to nothing)."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class BusTurnAmongTapsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()

    def wires(self, x0, x1):
        with self.p.edit("wires") as ed:
            for y in (0.0, 2.0, 4.0, 6.0):
                ed.add(self.s, M.Wire([(x0, y), (x1, y)]))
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

    def test_turned_among_them_refused(self):
        # (short wires, as the battery's: long ones are refused already, a bus wire along one)
        self.wires(4.0, 6.0)
        self.assertEqual(self.bus("5,4", "8,6"), [])
        self.assertTrue(any("turn among the wires side by side" in t for t in self.said),
                        self.said)

    def test_turned_past_them_one_off_each(self):
        # (4 wires 2" apart: wire 4's corner 6" below the clicked one's, clear of its own)
        self.wires(0.0, 30.0)
        got = self.bus("5,4", "8,14")
        self.assertEqual(sorted(q[0][1] for q in got), [0.0, 2.0, 4.0, 6.0])
        for q in got:
            self.assertEqual(q[0][0], q[1][0])          # (each leaves its own square)


if __name__ == "__main__":
    unittest.main()
