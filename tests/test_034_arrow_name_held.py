"""A source arrow's pair follows its wire's number only onto a name that is free (the long
battery, 0.34, seed 8203): a pair held at 110 on a wire now numbered 109 can't move to 109
(another pair has it), so it keeps 110; a new pair on a wire of 110 took 110 all the same, as
if the first were moving off it, and the two wires became one, the new destination numbered
109."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirenums


class ArrowNameHeldTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        self.lib = self.win.library

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def arrow(self, ed, which, at, name):
        d = M.ensure_block(ed, self.p, self.lib.get("symbol", which))
        e = ed.add(self.s, M.Insert(d.name, at, 0.0, 1.0, False, {"TAG": name}, d))
        self.assertEqual(e.pin_points()[0][1], at)
        return e

    def test_a_name_kept_by_a_pair_held_back_isnt_taken(self):
        self.assertTrue(wirenums.enabled(self.p))
        W = lambda y, num: M.Wire([(2.0, y), (6.0, y)], num=num, num_lock=bool(num))
        with self.p.edit("wires and arrows") as ed:
            w1 = ed.add(self.s, W(2.0, "109"))     # (pair 110's source wire, now 109)
            w2 = ed.add(self.s, W(4.0, ""))
            ed.add(self.s, W(6.0, "109"))          # (pair 109's)
            w4 = ed.add(self.s, W(8.0, "110"))     # (a new pair's source wire)
            w5 = ed.add(self.s, W(10.0, ""))
            self.arrow(ed, "Source arrow", (6.0, 2.0), "110")
            self.arrow(ed, "Destination arrow", (2.0, 4.0), "110")
            self.arrow(ed, "Source arrow", (6.0, 6.0), "109")
            new = [self.arrow(ed, "Source arrow", (6.0, 8.0), "A"),
                   self.arrow(ed, "Destination arrow", (2.0, 10.0), "A")]
            wirenums.sync(ed, self.p)
        group = {x.id for _s, x in wirenums.group_of(self.p, self.s, self.s.entities[w5.id])[1]}
        self.assertNotIn(w1.id, group, "the new pair's wire joined the held pair's")
        self.assertIn(w4.id, group)
        self.assertNotIn(w2.id, group)
        self.assertNotEqual({self.s.entities[e.id].attrs["TAG"] for e in new}, {"110"})


if __name__ == "__main__":
    unittest.main()
