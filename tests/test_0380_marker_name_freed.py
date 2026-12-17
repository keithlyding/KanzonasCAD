"""A conductor's two markers left with different names pair once what kept them apart is gone:
another marker sharing one of the names erased (the long battery, 0.38, seed 11301, step
2251: WC302919's conductor G on markers WC302919-G and WC302919-2, the second name also a
marker of cable WR911845; that marker deleted, the ends kept their two names), or a third
marker of the conductor moved to another cable (seed 9981, step 294: cable WR81733 renamed on
one sheet, its other sheet's two markers of conductor 2, WR81733-1 and WR81733-2, kept)."""
import math
import unittest

from tests import test_0377_cable_arrows as base
from tests import test_0379_conductor_sync as cs

from kanzonascad import fans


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

    def doubled(self):
        """W7's conductor 2 on three markers: W7-2 and W7-X on sheet 1, W7-2 on sheet 2."""
        self.v.show_sheet(self.s1.id)
        self.fan(self.lights(self.s1, "LTA", ys=self.YS), (8.0, 7.25), "W7")
        self.v.show_sheet(self.s2.id)
        self.fan(self.lights(self.s2, "LTB", 16.0, 13.0, ys=self.YS), (10.0, 7.25), "W7")
        third = self.of(self.s1, "W7")[2]
        with self.p.edit("typed") as ed:
            ed.change(self.s1, third.copy(attrs=dict(third.attrs, COND="2", TAG="W7-X")))
        far = [e for e in self.of(self.s2, "W7") if e.attrs["COND"] == "2"]
        self.assertEqual([e.attrs["TAG"] for e in far], ["W7-2", "W7-3"])
        with self.p.edit("Erase") as ed:
            ed.remove(self.s2, far[1].id)
        self.assertEqual(self.ends("W7", "2"), ["W7-2", "W7-2", "W7-X"])
        return far[0]

    def test_ends_pair_when_a_third_marker_leaves_the_cable(self):
        far = self.doubled()
        # (out of its jacket first, its conductor's line erased: since 0.39.1 a marker in a
        # jacket carries the jacket's cable)
        pins = [q for _n, q in far.pin_points()]
        with self.p.edit("Erase") as ed:
            for o in list(self.s2.entities.values()):
                ends = fans._line_ends(o)
                if ends and any(math.hypot(q[0] - x[0], q[1] - x[1]) < 1e-6
                                for q in pins for x in (ends[0], ends[-1])):
                    ed.remove(self.s2, o.id)
        self.assertIsNone(fans.jacket_of(self.s2, self.s2.entities[far.id]))
        far = self.s2.entities[far.id]
        with self.p.edit("Cable") as ed:
            ed.change(self.s2, far.copy(attrs=dict(far.attrs, CABLE="W9", TAG="W9-2")))
        self.assertEqual(self.ends("W7", "2"), ["W7-2", "W7-2"])
        self.win.undo()
        self.assertEqual(self.ends("W7", "2"), ["W7-2", "W7-2", "W7-X"])

    def test_ends_pair_when_the_other_sheets_jacket_is_renamed(self):
        """The same through the jacket, as the battery renamed it: the cable shared (a
        conductor on three markers), so only the jacket's sheet follows."""
        self.doubled()
        jacket = next(e for e in self.s2.inserts() if e.block == "Cable jacket")
        with self.p.edit("Cable") as ed:
            ed.change(self.s2, jacket.copy(attrs=dict(jacket.attrs, CABLE="W9")))
        self.assertEqual(sorted(e.attrs.get("CABLE") for e in self.marks(self.s2)),
                         ["W9"] * 3)
        self.assertEqual(self.ends("W7", "2"), ["W7-2", "W7-2"])


if __name__ == "__main__":
    unittest.main()
