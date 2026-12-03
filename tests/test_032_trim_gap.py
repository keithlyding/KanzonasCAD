"""Trim between two cutting edges a hair apart (the battery, 0.32, seed 6205, step 2065): a wire
drawn across an overload heater's two arcs, whose ends are 0.01" apart, trimmed between them.
Its two pieces were left 0.01" apart: one wire to the eye, two circuits. Such a cut isn't
made (the command line says why); a cut leaving a gap that shows is made as before."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class TrimGapTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.p, self.s = v.project, v.sheet()
        self.said = []
        v.messaged.connect(self.said.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def draw(self, gap):
        with self.p.edit("x") as ed:
            w = ed.add(self.s, M.Wire([(5.0, 3.0), (5.0, 7.0)]))
            ed.add(self.s, M.Line((4.0, 5.0 + gap / 2), (6.0, 5.0 + gap / 2)))
            ed.add(self.s, M.Line((4.0, 5.0 - gap / 2), (6.0, 5.0 - gap / 2)))
        return w.id

    def trim_at(self, q):
        self.v.run(C.TrimCmd)
        self.v.cmd.pick(q)
        self.v.cmd.enter()

    def test_a_hair_apart_is_refused(self):
        wid = self.draw(0.01)
        before = dict(self.s.entities)
        self.trim_at((5.0, 5.0))
        self.assertEqual(self.s.entities, before)
        self.assertIn(wid, self.s.entities)
        self.assertTrue(any(m.startswith("That cut leaves the wire's two pieces only")
                            for m in self.said), self.said)

    def test_a_gap_that_shows_is_cut(self):
        self.draw(0.25)
        self.trim_at((5.0, 5.0))
        ws = sorted(w.points for w in self.s.wires())
        self.assertEqual(ws, [[(5.0, 3.0), (5.0, 4.875)], [(5.0, 5.125), (5.0, 7.0)]])


if __name__ == "__main__":
    unittest.main()
