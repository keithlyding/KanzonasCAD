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

    def of(self, s, cable):
        return sorted((e for e in self.marks(s) if e.attrs.get("CABLE") == cable),
                      key=lambda e: -e.pos[1])

    def test_the_owners_two_four_conductor_cables(self):
        """The owner's cables (Dec 13 2026): 1A, 2A, 1B, 2B, and black, red, green, white, on the
        same two sheets; each destination takes its own source's names, and a name changed at
        either end follows at the other."""
        ys1, ys2 = (8.0, 7.5, 7.0, 6.5), (4.0, 3.5, 3.0, 2.5)
        named = {"W101": ["1A", "2A", "1B", "2B"], "W102": ["black", "red", "green", "white"]}
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=ys1), (8.0, 7.25), "W101")
        self.fan(self.lights(self.s1, "LTC", ys=ys2), (8.0, 3.25), "W102")
        for cable, names in named.items():
            for e, name in zip(self.of(self.s1, cable), names):
                self.renumber(self.s1, e, name)
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=ys1), (10.0, 7.25), "W101")
        self.fan(self.lights(self.s2, "LTD", 16.0, 13.0, ys=ys2), (10.0, 3.25), "W102")
        for cable, names in named.items():
            for s in (self.s1, self.s2):
                self.assertEqual([e.attrs["COND"] for e in self.of(s, cable)], names)
            self.assertEqual(fans.unmatched(self.p, cable), ([], []))
        # (changed at the destination, it follows at the source)
        self.renumber(self.s2, self.of(self.s2, "W102")[2], "orange")
        self.assertEqual([e.attrs["COND"] for e in self.of(self.s1, "W102")],
                         ["black", "red", "orange", "white"])
        self.renumber(self.s1, self.of(self.s1, "W101")[3], "3B")
        self.assertEqual([e.attrs["COND"] for e in self.of(self.s2, "W101")],
                         ["1A", "2A", "1B", "3B"])


if __name__ == "__main__":
    unittest.main()
