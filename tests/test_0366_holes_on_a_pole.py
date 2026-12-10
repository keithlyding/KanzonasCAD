"""A jumpered group of a terminal block of several poles (one "Terminal 3 phase w PE" symbol, a
terminal per pole): with the holes following the terminals drawn, a wire drawn on a pole's pin
goes in that pole's hole, the source in its first (the battery, 0.36.6, seed 36604, step 1474:
the only wire, on the second pole of a block jumpered 1, 2 and 4, was in hole 2-1, as it
should be; the battery's check read the block's last pole, 4, for every wire on it)."""
import unittest

from tests import battery_checks as BC
from tests import test_0343_terminal_plan_poles as base

from kanzonascad import holes, strips


class HolesOnAPoleTest(unittest.TestCase):
    T = base.TerminalPlanPolesTest
    setUp, tearDown = T.setUp, T.tearDown

    def test_a_wire_on_the_second_pole_in_its_own_hole(self):
        self.assertEqual(self.p.settings["hole_order"], "drawn")
        q = dict(self.s.entities[self.tb.id].pin_points())["3"]
        with self.p.edit("one wire left") as ed:
            for w in list(self.s.wires()):
                if not w.touches(q, 1e-6):
                    ed.remove(self.s, w.id)
            ed.project_settings({strips.SETTING: {strips.TAG_KEY + "TB201": {
                "jumpers": [["1", "2", "4"]]}}})
        g, = holes.groups(self.p)
        self.assertEqual([r.num for r in g.rows], ["1", "2", "4"])
        self.assertEqual(len(g.entries), 1)
        x = g.entries[0]
        self.assertEqual((x.place[2], x.source, x.hole), ("3", True, ("2", 1)))
        BC.holes_right(self.p)


if __name__ == "__main__":
    unittest.main()
