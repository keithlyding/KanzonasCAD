"""A conductor whose two ends have different names, one of them also another marker's, pairs
once that other marker is erased: the name is the end's alone then (the long battery, 0.38,
seed 11301, step 2251: WC302919's conductor G on markers WC302919-G and WC302919-2, the second
name also a marker of cable WR911845; that marker deleted, the ends kept their two names)."""
import unittest

from tests import test_0377_cable_arrows as base
from tests import test_0379_conductor_sync as cs


class MarkerNameFreedTest(unittest.TestCase):
    setUp, tearDown = base.CableArrowsTest.setUp, base.CableArrowsTest.tearDown
    lights, fan = base.CableArrowsTest.lights, base.CableArrowsTest.fan
    marks = cs.ConductorSyncTest.marks
    YS = (8.0, 7.5, 7.0, 6.5)

    def of(self, s, cable):
        return sorted((e for e in self.marks(s) if e.attrs.get("CABLE") == cable),
                      key=lambda e: -e.pos[1])

    def ends(self, cable, cond):
        return sorted(e.attrs.get("TAG") for sh in (self.s1, self.s2)
                      for e in self.of(sh, cable) if e.attrs["COND"] == cond)

    def test_ends_pair_when_a_shared_name_is_freed(self):
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=self.YS), (8.0, 7.25), "W7")
        self.fan(self.lights(self.s1, "LTC", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "W8")
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "W7")
        far = next(e for e in self.of(self.s2, "W7") if e.attrs["COND"] == "2")
        other = self.of(self.s1, "W8")[0]
        with self.p.edit("typed") as ed:
            ed.change(self.s2, far.copy(attrs=dict(far.attrs, TAG="W7-Z")))
            ed.change(self.s1, other.copy(attrs=dict(other.attrs, TAG="W7-Z")))
        self.assertEqual(self.ends("W7", "2"), ["W7-2", "W7-Z"])
        with self.p.edit("Erase") as ed:
            ed.remove(self.s1, other.id)
        self.assertEqual(self.ends("W7", "2"), ["W7-2", "W7-2"])
        self.win.undo()
        self.assertEqual(self.ends("W7", "2"), ["W7-2", "W7-Z"])


if __name__ == "__main__":
    unittest.main()
