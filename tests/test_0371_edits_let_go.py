"""Move, Rotate, Scale, Mirror and Array let go of what they edited, as Copy does (the owner,
Dec 12 2026, asked whether the other edit commands should clear the selection when they end:
"Yes, all of them"): once the command has ended, nothing is selected. Stretch and Offset already
start with nothing selected."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class EditsLetGoTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        with self.p.edit("x") as ed:
            self.line = ed.add(self.s, M.Line((1.0, 1.0), (2.0, 1.0)))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def run_it(self, cls, *typed):
        """The line selected, cls run and answered with typed: (the steps it made, what is
        selected once it has ended)."""
        n = len(self.p.undo_stack)
        self.v.set_selection({self.line.id})
        self.v.run(cls)
        type_in(self.v, *typed)
        if self.v.cmd is not None:
            self.v.enter()
        self.assertIsNone(self.v.cmd)
        return len(self.p.undo_stack) - n, set(self.v.selection())

    def test_move(self):
        self.assertEqual(self.run_it(C.MoveCmd, "1,1", "3,4"), (1, set()))
        self.assertEqual(self.s.entities[self.line.id].p1, (3.0, 4.0))

    def test_rotate(self):
        self.assertEqual(self.run_it(C.RotateCmd, "1,1", "90"), (1, set()))

    def test_scale(self):
        self.assertEqual(self.run_it(C.ScaleCmd, "1,1", "2"), (1, set()))

    def test_mirror(self):
        got = self.run_it(C.MirrorCmd, "0,0", "0,5", "Y")
        self.assertEqual(got, (1, set()))

    def test_array(self):
        got = self.run_it(C.ArrayCmd, "R", "2", "2", "1", "1")
        self.assertEqual(got, (1, set()))
        self.assertEqual(len([e for e in self.s.entities.values() if e.kind == "line"]), 4)

    def test_stretch(self):
        # (Stretch starts with nothing selected, picking by its own window)
        got = self.run_it(C.StretchCmd, "1.9,0.9", "2.1,1.1", "2,1", "2,2")
        self.assertEqual(got, (1, set()))
        self.assertEqual(self.s.entities[self.line.id].p2, (2.0, 2.0))

    def test_offset(self):
        n = len(self.p.undo_stack)
        self.v.set_selection({self.line.id})
        self.v.run(C.OffsetCmd)
        type_in(self.v, "0.5")
        self.v.cmd.pick((1.5, 1.0))
        type_in(self.v, "1.5,2")
        self.v.enter()
        self.assertIsNone(self.v.cmd)
        self.assertEqual(len(self.p.undo_stack) - n, 1)
        self.assertEqual(set(self.v.selection()), set())

    def test_esc_lets_go_too(self):
        self.v.set_selection({self.line.id})
        self.v.run(C.MoveCmd)
        type_in(self.v, "1,1")
        self.v.cancel()
        self.assertIsNone(self.v.cmd)
        self.assertEqual(set(self.v.selection()), set())
        self.assertEqual(self.s.entities[self.line.id].p1, (1.0, 1.0))


if __name__ == "__main__":
    unittest.main()
