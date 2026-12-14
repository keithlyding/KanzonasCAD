"""Fan in/out's cable point snaps to the middle of the conductors' ends (the owner, Dec 12
2026: "can the fan in/fan out be able to snap to the center point of the wires? Right now, I
can't get it to snap in the very middle of the wires")."""
import unittest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class FanMiddleSnapTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = True
        self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        s = self.v.sheet()
        # four wires ending at x = 6: their middle (6, 7.25) is no wire's end or midpoint
        with self.p.edit("wires") as ed:
            self.ws = [ed.add(s, M.Wire([(2.0, y), (6.0, y)])) for y in (8.0, 7.5, 7.0, 6.5)]

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def snap_at(self, p):
        self.v.cursor = p
        return self.v.object_snap(p, {"mid"})

    def test_the_middle_of_the_ends_snaps_while_asking_for_the_cable_point(self):
        self.assertIsNone(self.snap_at((6.02, 7.26)))
        self.v.set_selection({w.id for w in self.ws})
        self.v.run(C.FanCmd)
        self.assertEqual(self.v.cmd.step, "point")
        self.assertEqual(self.snap_at((6.02, 7.26)), ("mid", (6.0, 7.25)))
        # (of the ends nearer the cursor: at the other end, their middle there)
        self.assertEqual(self.snap_at((2.02, 7.24)), ("mid", (2.0, 7.25)))

    def test_in_line_with_the_middle_by_extension(self):
        # (hovered, the middle is picked up for Extension: the point off to the side, level
        # with it)
        self.v.osnap_modes = {"mid", "ext"}
        self.v.set_selection({w.id for w in self.ws})
        self.v.run(C.FanCmd)
        self.v.cursor = (6.01, 7.26)
        self.v.resolve(self.v.cursor)
        self.v._acquire()
        self.v.cursor = (8.0, 7.27)
        self.assertEqual(self.v.object_snap(self.v.cursor), ("ext", (8.0, 7.25)))

    def test_only_a_midpoint(self):
        # (no line of its own: nothing for Nearest or Intersection between the ends)
        self.v.set_selection({w.id for w in self.ws})
        self.v.run(C.FanCmd)
        self.v.cursor = (6.0, 7.3)
        got = self.v.object_snap((6.0, 7.3), {"near", "int"})
        self.assertTrue(got is None or got[1][1] in (7.5, 7.0), got)

    def test_not_offered_once_the_point_is_given(self):
        self.v.set_selection({w.id for w in self.ws})
        self.v.run(C.FanCmd)
        self.v.cmd.point((8.0, 7.25))
        self.assertEqual(self.v.cmd.step, "cable")
        self.assertEqual(self.v.cmd.drawn(), [])
        self.v.cmd.finish()


if __name__ == "__main__":
    unittest.main()
