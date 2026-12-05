"""A second source arrow of a name (its name stale) takes its wire's number also when a pair on
that same wire goes by it: nothing is joined that wasn't already (the sweep, 0.33, seed 7510:
9036 typed on a wire of 706, its pair renamed 9036, and a second source of 706 on a wire of
that net kept 706). One whose wire's number a pair on another wire goes by keeps its name."""
import unittest

from kanzonascad import model as M
from kanzonascad import wirenums


class _Edit:
    def __init__(self):
        self.changed = []

    def change(self, sheet, ent):
        self.changed.append((sheet, ent))


class SecondSourceTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project()
        self.s = self.p.make_sheet("One")
        self.arrow = M.Insert(wirenums.ARROWS[0], (6.0, 5.0), attrs={"TAG": "706"})
        self.s.entities[7] = self.arrow
        self.arrow.id = 7

    def named(self, used):
        ed = _Edit()
        wirenums._name_unnamed(ed, used, [(self.s, 7, "net")], {"net": "9036"})
        return [e.attrs["TAG"] for _s, e in ed.changed]

    def test_a_pair_on_the_same_wire_has_the_number(self):
        self.assertEqual(self.named({"9036": "net", "706": "other"}), ["9036"])

    def test_a_pair_on_another_wire_has_the_number(self):
        self.assertEqual(self.named({"9036": "other", "706": "other"}), [])

    def test_no_pair_has_the_number(self):
        self.assertEqual(self.named({"706": "other"}), ["9036"])


if __name__ == "__main__":
    unittest.main()
