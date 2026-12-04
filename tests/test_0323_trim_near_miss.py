"""Trim leaves no wire end a hair from a wire or pin it doesn't join (the long battery, 0.32.3,
seed 32304, step 461: a wire on a bill of materials page trimmed at a column line of its
table, which ran 0.0056" beside a wire it crossed, its end left that near it, looking joined
and not joined). The end stops short of it instead, as at a wire it only crossed."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import crossings
from kanzonascad import geometry as G
from kanzonascad import model as M


class TrimNearMissTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def trim(self, q):
        self.v.run(C.TrimCmd)
        self.v.cmd.pick(q)
        self.v.cmd.finish()

    def test_cut_at_a_line_beside_a_crossed_wire(self):
        with self.p.edit("setup") as ed:
            w = ed.add(self.s, M.Wire([(1.75, 10.0), (12.0, 10.0)]))
            other = ed.add(self.s, M.Wire([(2.5, 11.25), (2.5, 8.25)]))
            ed.add(self.s, M.Line((2.4944, 10.5), (2.4944, 9.5), layer="0"))
            ed.add(self.s, M.Line((3.5880, 10.5), (3.5880, 9.5), layer="0"))
        self.trim((3.0, 10.0))
        left = [x for x in self.s.wires() if x.id != other.id and x.points[0] == (1.75, 10.0)]
        self.assertEqual(len(left), 1)
        end = left[0].points[-1]
        gap = crossings.SIZE * self.s.k()
        self.assertGreaterEqual(other.distance(end), gap / 2 - 1e-9)
        self.assertLess(end[0], 2.4944)
        # (the right-hand piece starts at the other line, nothing near it)
        right = [x for x in self.s.wires() if x.points[-1] == (12.0, 10.0)]
        self.assertEqual([tuple(x.points[0]) for x in right], [(3.588, 10.0)])

    def test_cut_beside_a_pin_stops_short_of_it(self):
        d = M.BlockDef("Test pin", "symbol", [M.Circle((0.0, 0.0), 0.1)],
                       pins=[{"name": "1", "pos": (0.0, 0.0)}], prefix="X", role="device")
        with self.p.edit("setup") as ed:
            d = M.ensure_block(ed, self.p, d)
            ed.add(self.s, M.Insert(d.name, (5.0, 5.004), 0.0, 1.0, False, {"TAG": "X1"}, d))
            ed.add(self.s, M.Wire([(1.0, 5.0), (9.0, 5.0)]))
            ed.add(self.s, M.Line((5.0, 4.0), (5.0, 4.9), layer="0"))
            ed.add(self.s, M.Line((5.0, 5.1), (5.0, 6.0), layer="0"))
            ed.add(self.s, M.Line((7.0, 4.0), (7.0, 6.0), layer="0"))
        self.trim((6.0, 5.0))
        left = [x for x in self.s.wires() if x.points[0] == (1.0, 5.0)]
        self.assertEqual(len(left), 1)
        self.assertGreater(G.dist(left[0].points[-1], (5.0, 5.004)), 0.01)


if __name__ == "__main__":
    unittest.main()
