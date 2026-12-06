"""A wire's end moved off the pin it was on, on across the symbol to its other pin, doesn't run
through the pin it left: dragged by its grip (the sweep, 0.34, seed 8305, step 1670: an
overload's L2 wire dragged to its T2, straight through L2, that pole shorted; a later bus
landing there found L2 with no wire of its own), or by Stretch (seeds 8104, 8203, 8303) or
Scoot (8206). That pin counted as one the wire touched before, so it was kept."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import geometry as G
from kanzonascad import model as M


class EndDragOffItsPinTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def coil_and_wire(self):
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Relay coil"), {})
        type_in(self.v, "10,10")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        coil = [e for e in self.s.inserts()][0]
        (_n1, a), (_n2, b) = coil.pin_points()[:2]
        self.assertAlmostEqual(a[1], b[1])          # (side by side, across)
        left, right = (a, b) if a[0] < b[0] else (b, a)
        with self.p.edit("wire") as ed:
            w = ed.add(self.s, M.Wire([(left[0] - 1.0, left[1]), left]))
        return w, left, right

    def check(self, w, left, right):
        got = self.s.entities[w.id].points
        self.assertTrue(G.dist(got[-1], right) < 1e-9, got)
        inner = got[1:-1]
        on_left = any(G.dist_to_segment(left, x, y) < 1e-6
                      for x, y in zip(got, got[1:])) or any(G.dist(left, q) < 1e-6
                                                            for q in inner)
        self.assertFalse(on_left, "the wire runs through the pin it left: %r" % (got,))

    def test_dragged_by_its_grip(self):
        w, left, right = self.coil_and_wire()
        self.v.set_selection({w.id})
        self.v.run(C.GripCmd, w, 1)
        type_in(self.v, "%r,%r" % right)
        self.assertIsNone(self.v.cmd)
        self.check(w, left, right)

    def test_stretched(self):
        w, left, right = self.coil_and_wire()
        # (a crossing window round the wire's end only, the coil's middle outside it)
        box = (left[0] - 0.05, left[1] - 0.05, left[0] + 0.05, left[1] + 0.05)
        got = C.stretched(self.s, box, right[0] - left[0], right[1] - left[1])
        self.assertEqual([e.id for e in got], [w.id])
        olds = {w.id: self.s.entities[w.id]}
        with self.p.edit("Stretch") as ed:
            C.put_changed(ed, self.s, got)
            C._stretched_clear(ed, self.s, olds)
        self.check(w, left, right)


if __name__ == "__main__":
    unittest.main()
