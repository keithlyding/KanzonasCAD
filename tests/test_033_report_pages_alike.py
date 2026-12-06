"""A bill of materials' pages are always laid out alike: a page given a scale of its own gives
it to every page in that same step, not put back at some later edit of a part it lists (the
sweep, 0.33, seed 7501: a second page set to 1:60 on its own went back to 1:1 when Update
numbers retagged parts, the devices drawn on it fell in other zones, and Update numbers run
again numbered them in another order). The page's own change is kept as it was made: a text on
it kept its size in drawing units with "Text and dimensions keep their size on paper" off."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import report_sheets as RS
from kanzonascad import scalefit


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

    def layout(self, sheet):
        d = sheet.meta_dict()
        return {k: d.get(k) for k in RS.LAYOUT}

    def test_a_page_scaled_alone_gives_its_scale_to_every_page(self):
        first, second = self.pages[0], self.pages[1]
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_scale(second, 1 / 60.0, "1:60")
        self.assertEqual(second.scale, 1 / 60.0)
        self.assertEqual(first.scale, 1 / 60.0)
        self.assertEqual(self.layout(first), self.layout(second))
        self.assertFalse(RS.stale(self.p, "bom"))
        # (and an edit of a part it lists leaves the pages' layout as it is)
        before = self.layout(second)
        e = next(x for x in self.s.inserts() if x.attrs.get("TAG") == "CR1")
        with self.p.edit("retag") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, TAG="CR500", TAG_LOCK="1")))
        self.assertEqual(self.layout(second), before)

    def test_its_own_texts_kept_as_scaled(self):
        second = self.pages[1]
        with self.p.edit("note") as ed:
            t = ed.add(second, M.Text((2.0, 2.0), "Note", 0.1))
        scalefit.apply(self.p, second, "1:4", 0.25, paper_text=False)
        self.assertEqual(second.scale, 0.25)
        self.assertAlmostEqual(second.entities[t.id].height, 0.1)


if __name__ == "__main__":
    unittest.main()
