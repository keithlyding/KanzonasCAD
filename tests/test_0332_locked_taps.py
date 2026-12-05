"""A wire tapped off a wire on a page whose numbers were locked (Lock numbers...) takes a tap
number no locked wire has (the owner, Dec 5 2026: "When I'm adding wires on a page that I
have previously locked ... it is giving duplicated wires out automatically. It does know
they're duplicates, but it shouldn't be handing those out"): the next free one, not the one
its place among the taps would give."""
import unittest
from collections import Counter

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirenums as WN


class LockedTapsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def add(self, *runs):
        with self.p.edit("wires") as ed:
            return [ed.add(self.s, M.Wire(r)).id for r in runs]

    def nums(self):
        return [w.num for w in self.s.wires() if w.num]

    def test_a_new_tap_on_a_locked_page_is_no_duplicate(self):
        main, = self.add([(2, 8), (12, 8)])
        self.add(*[[(x, 8), (x, 6)] for x in (4, 6, 8)])
        was = sorted(self.nums())
        self.assertEqual(len(was), len(set(was)), was)
        with self.p.edit("Lock numbers") as ed:
            WN.set_locks(ed, self.s, list(self.s.wires()), True)
        # (first along the wire: by its place it would be the first tap, -1, which is locked)
        new, = self.add([(3, 8), (3, 6)])
        got = self.s.entities[new].num
        base = self.s.entities[main].num
        self.assertTrue(got and got.startswith(base), got)
        self.assertNotIn(got, was)
        dup = [n for n, c in Counter(self.nums()).items() if c > 1]
        self.assertEqual(dup, [])
        # (the locked numbers as they were)
        self.assertEqual(sorted(n for n in self.nums() if n != got), was)

    def test_two_new_taps_take_two_numbers(self):
        self.add([(2, 8), (12, 8)])
        self.add(*[[(x, 8), (x, 6)] for x in (4, 6)])
        with self.p.edit("Lock numbers") as ed:
            WN.set_locks(ed, self.s, list(self.s.wires()), True)
        self.add([(3, 8), (3, 6)], [(5, 8), (5, 6)])
        dup = [n for n, c in Counter(self.nums()).items() if c > 1]
        self.assertEqual(dup, [])


if __name__ == "__main__":
    unittest.main()
