"""Move refuses to leave a wire's run lying through a pin (the owner, Dec 4 2026, of the long
battery's seed 32302, step 897: a wire moved with the drawing round it, not with the drive its
end was on, landed with its run on the drive's other pin, joined to nothing; asked whether
Move should refuse that, "B": yes). The step is undone and the command line says which pin,
as a grip drag says it; an end put on a pin still lands there."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


def two_pin_block():
    return M.BlockDef("Test two pins", "symbol",
                      [M.Polyline([(-0.5, 0.0), (0.5, 0.0), (0.5, 1.0), (-0.5, 1.0)], True)],
                      pins=[{"name": "L1", "pos": (0.0, 0.0)},
                            {"name": "L2", "pos": (0.0, 1.0)}],
                      prefix="VFD", role="device")


class MoveThroughPinTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("setup") as ed:
            d = M.ensure_block(ed, self.p, two_pin_block())
            self.vfd = ed.add(self.s, M.Insert(d.name, (5.0, 5.0), 0.0, 1.0, False,
                                               {"TAG": "VFD1"}, d))
            self.w = ed.add(self.s, M.Wire([(0.0, 4.0), (10.0, 4.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def move(self, ids, d):
        self.v.set_selection(set(ids))
        self.v.run(C.MoveCmd)
        type_in(self.v, "0,0")
        type_in(self.v, "%g,%g" % d)

    def test_a_run_moved_onto_a_pin_is_refused(self):
        n = len(self.p.undo_stack)
        said = []
        self.v.messaged.connect(said.append)
        self.move([self.w.id], (0.0, 1.0))                 # (its run on pin L1 at 5,5)
        self.assertEqual(self.s.entities[self.w.id].points, [(0.0, 4.0), (10.0, 4.0)])
        self.assertEqual(len(self.p.undo_stack), n)
        self.assertTrue(any("pin L1 of VFD1" in m for m in said), said)

    def test_moved_clear_of_the_pins_or_an_end_onto_one(self):
        self.move([self.w.id], (0.0, 0.5))                 # (between the pins)
        self.assertEqual(self.s.entities[self.w.id].points, [(0.0, 4.5), (10.0, 4.5)])
        with self.p.edit("short") as ed:
            w2 = ed.add(self.s, M.Wire([(5.0, 3.0), (8.0, 3.0)]))
        self.move([w2.id], (0.0, 2.0))                     # (its end lands on L1)
        self.assertEqual(self.s.entities[w2.id].points[0], (5.0, 5.0))

    def test_a_nudge_onto_a_pin_is_refused(self):
        with self.p.edit("near") as ed:
            w = ed.change(self.s, self.s.entities[self.w.id].copy(
                points=[(0.0, 4.9), (10.0, 4.9)]))
        self.v.set_selection({w.id})
        self.assertEqual(self.v.nudge(0.0, 0.1), 0)
        self.assertEqual(self.s.entities[w.id].points, [(0.0, 4.9), (10.0, 4.9)])

    def test_a_run_already_through_a_pin_moves_with_its_symbol(self):
        # (the long battery, seed 32305, step 1456: a wire that already ran through a pin,
        # moved with the symbol, was refused, the pins it touched before read where the
        # symbol had gone; Move and a nudge keep the drawing as it was, moved)
        with self.p.edit("through") as ed:
            w = ed.change(self.s, self.s.entities[self.w.id].copy(
                points=[(0.0, 5.0), (10.0, 5.0)]))
        self.move([w.id, self.vfd.id], (1.0, 2.0))
        self.assertEqual(self.s.entities[w.id].points, [(1.0, 7.0), (11.0, 7.0)])
        self.assertEqual(self.s.entities[self.vfd.id].pos, (6.0, 7.0))
        self.v.set_selection({w.id, self.vfd.id})
        self.assertEqual(self.v.nudge(0.0, 0.5), 2)
        self.assertEqual(self.s.entities[w.id].points, [(1.0, 7.5), (11.0, 7.5)])


if __name__ == "__main__":
    unittest.main()
