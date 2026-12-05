"""A bill of materials' pages are always laid out as its first: a page given a scale of its own
goes back to the first page's in that same step, not at some later edit of a part it lists (the
sweep, 0.33, seed 7501: a second page set to 1:60 on its own went back to 1:1 when Update
numbers retagged parts, the devices drawn on it fell in other zones, and Update numbers run
again numbered them in another order)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import report_sheets as RS


class PagesAlikeTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        d = self.win.library.get("symbol", "Relay coil")
        with self.p.edit("coils") as ed:
            for i in range(120):
                ed.add(self.s, M.Insert(d.name, (1.0 + (i % 12), 1.0 + i // 12), 0.0, 1.0,
                                        False, {"TAG": "CR%d" % (i + 1), "CAT": "X-%d" % i},
                                        d, 0.1))
        self.pages = self.win.report_sheet("bom")
        self.assertGreater(len(self.pages), 1)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_a_page_scaled_alone_takes_the_first_pages_layout_at_once(self):
        first, second = self.pages[0], self.pages[1]
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_scale(second, 1 / 60.0, "1:60")
        self.assertEqual(second.scale, first.scale)
        self.assertFalse(RS.stale(self.p, "bom"))
        # (and an edit of a part it lists leaves that page's layout as it is)
        before = second.meta_dict()
        e = next(x for x in self.s.inserts() if x.attrs.get("TAG") == "CR1")
        with self.p.edit("retag") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, TAG="CR500", TAG_LOCK="1")))
        after = second.meta_dict()
        self.assertEqual({k: after.get(k) for k in RS.LAYOUT},
                         {k: before.get(k) for k in RS.LAYOUT})


if __name__ == "__main__":
    unittest.main()
