"""A wire end pulled onto a pin or wire never goes onto a point its own wire is on already (the
nightly battery, 0.33.3, seed 202612064, step 476: a wire 0.008" long from a pin, moved by
Stretch, had its other end pulled onto that same pin and was left with no length at all)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M
from kanzonascad import wires as W


class PullShortWireTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_not_onto_its_own_pin(self):
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Relay coil"), {})
        type_in(self.v, "10,10")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        ins = [e for e in self.s.inserts()][-1]
        q = ins.pin_points()[0][1]
        far = (q[0] + 0.0058, q[1] + 0.0058)        # (0.0082" from the pin)
        with self.p.edit("short wire") as ed:
            w = ed.add(self.s, M.Wire([q, far]))
        with self.p.edit("pull") as ed:
            W.pull_on(ed, self.s, [(w.id, -1)])
        got = self.s.entities[w.id].points
        self.assertGreater(G.dist(got[0], got[-1]), 0.008, got)
        self.assertEqual([tuple(x) for x in got], [tuple(q), far])


if __name__ == "__main__":
    unittest.main()
