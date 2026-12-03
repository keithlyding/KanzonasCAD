"""Fit on a page of a list that keeps itself up to date (the table of contents, the bill of
materials): its table is drawn again at its place on the paper at whatever scale the page is
given, so Fit and the status bar measure only what else is drawn there (the battery, 0.32.2,
seed 7201, step 165: wires drawn on a table of contents fit at 1:5, and Fit, measuring the
table with them, chose 1:6). A page with nothing but its table is measured as before."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import report_sheets
from kanzonascad import scalefit as F


class FitReportPageTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "contents")
        self.page = [s for s in self.p.sheets if s.report == "contents"][0]
        self.v.show_sheet(self.page.id)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_fit_measures_the_drawing_not_the_table(self):
        table = F.drawing_box(self.page)
        self.assertIsNotNone(table)
        self.assertIsNotNone(F.fit_for(self.p, self.page))     # (the table alone: as before)
        with self.p.edit("wires") as ed:
            for pts in ([(40.0, 40.0), (100.0, 40.0)], [(100.0, 40.0), (100.0, 80.0)]):
                ed.add(self.page, M.Wire(pts))
        self.assertEqual(F.drawing_box(self.page), (40.0, 40.0, 100.0, 80.0))
        want = F.best_scale(60.0, 40.0, *F.room(self.p, self.page))
        self.assertEqual(F.fit_for(self.p, self.page), want)
        self.win.fit_scale()
        self.assertAlmostEqual(self.page.scale, want[1])
        self.assertIsNone(F.outside(self.p, self.page))
        # (the table drawn again for that scale, at its place on the paper)
        self.assertFalse(report_sheets.contents_stale(self.p))
        k = self.page.k()
        got = None
        for e in self.page.entities.values():
            if e.layer == report_sheets.LAYER:
                b = e.bbox()
                got = b if got is None else (min(got[0], b[0]), min(got[1], b[1]),
                                             max(got[2], b[2]), max(got[3], b[3]))
        for a, b in zip(got, table):
            self.assertAlmostEqual(a / k, b, places=6)


if __name__ == "__main__":
    unittest.main()
