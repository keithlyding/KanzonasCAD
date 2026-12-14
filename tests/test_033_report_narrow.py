"""A report drawn in a room too narrow for its columns at the usual text size is drawn
smaller, every cell showing the start of what it holds, never only an ellipsis (the sweep,
0.33, seed 7407: a title block strip left the drawing 2.7" of a 17" sheet, and every cell of
the ten-column materials report came out as "..."). A table that fits is never drawn smaller
(0.37.9: it may be drawn bigger, to fill its page)."""
import unittest

from kanzonascad import model as M
from kanzonascad import report_sheets as RS

HEAD = ["Kind", "Size", "Maker", "Catalog", "Pieces", "Lengths", "Total", "Stock",
        "Stock pieces", "Sheets"]
ROWS = [["DIN rail", "TS35 x 7.5 mm", "Acme", "PN-1", "5", '6.00", 6.00"', '21.00"',
         '39.37"', "1", "ii, iii"],
        ["Wire duct", "1 x 5", "Acme", "PN-2", "2", '3.00"', '6.00"', '72.00"', "1", "5"]]


def texts(page):
    return [e for e in page if isinstance(e, M.Text)]


class NarrowTest(unittest.TestCase):
    def test_every_cell_shows_the_start_of_its_text(self):
        p = M.Project()
        s = p.make_sheet("Materials")
        s.size = "ANSI B (17 x 11)"
        s.reserve = ("right", 14.181882352941175)
        # (twenty columns: too many for that room at the usual size whatever the font's
        # letter widths; the battery measures by Arial's, where ten were)
        head, rows = HEAD * 2, [r * 2 for r in ROWS]
        page, = RS.pages(p, s, head, rows)
        got = texts(page)
        self.assertEqual(len(got), len(head) * 3)
        for t in got:
            self.assertTrue(t.text.rstrip(RS.ELLIPSIS), "a cell shows only %r" % t.text)
        self.assertLess(got[0].height, RS.TEXT_H)
        from kanzonascad.scalefit import room
        area, _tb = room(p, s)
        right = max(e.bbox()[2] for e in page)
        self.assertLessEqual(right, area[2] + 1e-9)

    def test_a_table_that_fits_is_never_drawn_smaller(self):
        p = M.Project()
        page, = RS.pages(p, p.make_sheet("Materials"), HEAD[:3], [r[:3] for r in ROWS])
        hs = {t.height for t in texts(page)}
        self.assertEqual(len(hs), 1)
        self.assertGreaterEqual(hs.pop(), RS.TEXT_H)


if __name__ == "__main__":
    unittest.main()
