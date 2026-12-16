"""Update numbers and cross-references, keep and only fix, on several sheets (the sweep, 0.39,
seed 13006, step 1432): a page in Roman numerals had all of LT1 to LT99 taken, one of them by
a light on page 34 (its tag of no page, as a Roman page's are), and lights of its own with no
tag. The sheets are fixed in order: the Roman page's lights found no count free, then page
34's light took LT3499 (its count kept) and gave LT99 up, too late. Now the pass runs again
when it left a device with no tag, so the freed count goes to it, and the window doesn't ask
about more digits for a page that isn't full."""

import unittest

from tests.util import window

from kanzonascad import model as M
from kanzonascad import tags


class FreedCountsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.asked = []
        self.win.ask_tag_digits = lambda _p, full, _w: self.asked.append(sorted(full))
        self.coil = self.win.library.get("symbol", "Relay coil")
        self.roman = self.v.sheet()
        self.other = self.p.make_sheet("Thirty-four")
        with self.p.edit("sheets") as ed:
            ed.add_sheet(self.other)
            ed.sheet_meta(self.roman, number="i")
            ed.sheet_meta(self.other, number="34")
        self.assertEqual(tags.tag_page(self.p, self.roman), "")
        self.assertEqual(tags.tag_page(self.p, self.other), "34")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def test_a_count_given_up_on_a_later_sheet_goes_to_an_untagged_device(self):
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, self.coil)
            for i in range(1, 99):
                ed.add(self.roman, M.Insert(d.name, (1.0 + (i % 15), 1.0 + (i // 15) * 0.9),
                                            defn=d, attrs={"TAG": "CR%d" % i, "DEV": "d%d" % i}))
            bare = ed.add(self.roman, M.Insert(d.name, (14.0, 9.0), defn=d, attrs={"DEV": "u"}))
            away = ed.add(self.other, M.Insert(d.name, (3.0, 3.0), defn=d,
                                               attrs={"TAG": "CR99", "DEV": "a"}))
        with self.p.edit("Update numbers") as ed:
            self.assertEqual(tags.fix_sheets(ed, self.p, [self.roman, self.other]), 2)
        self.assertEqual(self.other.entities[away.id].attrs["TAG"], "CR3499")
        self.assertEqual(self.roman.entities[bare.id].attrs.get("TAG"), "CR99")
        self.assertEqual(self.asked, [])

    def test_a_page_still_full_is_asked_about_once(self):
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, self.coil)
            for i in range(1, 100):
                ed.add(self.roman, M.Insert(d.name, (1.0 + (i % 15), 1.0 + (i // 15) * 0.9),
                                            defn=d, attrs={"TAG": "CR%d" % i, "DEV": "d%d" % i}))
            bare = ed.add(self.roman, M.Insert(d.name, (14.0, 9.0), defn=d, attrs={"DEV": "u"}))
            ed.add(self.other, M.Insert(d.name, (3.0, 3.0), defn=d,
                                        attrs={"TAG": "CR3401", "DEV": "a"}))
        with self.p.edit("Update numbers") as ed:
            self.assertEqual(tags.fix_sheets(ed, self.p, [self.roman, self.other]), 0)
        self.assertNotIn("TAG", self.roman.entities[bare.id].attrs)
        self.assertEqual(self.asked, [[("CR", "")]])


if __name__ == "__main__":
    unittest.main()
