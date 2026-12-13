"""A cable's second end fanned takes the conductor numbers its first end has (the owner, Dec 13
2026, after 0.37.9: "if I change conductors on the source cable, I still have to change them on
the destination cable": the source renumbered to letters, then the destination erased and
fanned again, which numbered it 1, 2, 3; the two ends no longer matched, so a number changed
at one end had nothing to follow it at the other)."""
import unittest

from tests import test_0377_cable_arrows as base
from tests import test_0379_conductor_sync as cs

from kanzonascad import fans


class FanTakesOtherEndTest(unittest.TestCase):
    setUp, tearDown = base.CableArrowsTest.setUp, base.CableArrowsTest.tearDown
    lights, fan = base.CableArrowsTest.lights, base.CableArrowsTest.fan
    marks, renumber = cs.ConductorSyncTest.marks, cs.ConductorSyncTest.renumber

    def top_down(self, s):
        return [e.attrs["COND"] for e in sorted(
            (e for e in s.inserts() if fans.is_marker(e)), key=lambda e: -e.pos[1])]

    def source_lettered(self):
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA"), (8.0, 7.5), "W101")
        for e, letter in zip(sorted(self.marks(self.s1), key=lambda e: -e.pos[1]), "ABC"):
            self.renumber(self.s1, e, letter)
        self.assertEqual(self.top_down(self.s1), ["A", "B", "C"])

    def test_the_destination_takes_the_sources_letters(self):
        self.source_lettered()
        # (the destination's conductors come in from the right, as where a cable arrives)
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0), (10.0, 7.5), "W101")
        self.assertEqual(self.top_down(self.s2), ["A", "B", "C"])
        self.assertEqual(fans.unmatched(self.p, "W101"), ([], []))
        # (and a number changed at the source now follows at the destination)
        top = max(self.marks(self.s1), key=lambda e: e.pos[1])
        self.renumber(self.s1, top, "X")
        self.assertEqual(self.top_down(self.s2), ["X", "B", "C"])

    def test_a_different_count_is_numbered_from_one(self):
        self.source_lettered()
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=(8.0, 7.5)), (10.0, 7.5), "W101")
        self.assertEqual(self.top_down(self.s2), ["1", "2"])

    def test_a_new_cable_is_numbered_from_one(self):
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0), (10.0, 7.5), "W202")
        self.assertEqual(self.top_down(self.s2), ["1", "2", "3"])


if __name__ == "__main__":
    unittest.main()
