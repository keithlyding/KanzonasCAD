"""Report sheets centered and enlarged (the owner, Dec 13 2026, of a table of contents drawn in
the top left corner at the usual size: "It is hard to see if I have the entire set of
drawings bound on the left. There is also a lot of wasted space"; answer: centered in the room
the border and title block leave, drawn bigger to fill it, kept clear of the left side for
binding, on every report sheet)."""
import unittest

from kanzonascad import model as M
from kanzonascad import report_sheets as RS
from kanzonascad.scalefit import room


def texts(page):
    return [e for e in page if isinstance(e, M.Text)]


def box(page):
    bs = [e.bbox() for e in page if isinstance(e, M.Line)]
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs),
            max(b[3] for b in bs))


class CenteredTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project()
        self.s = self.p.make_sheet("Contents")
        self.s.size = "ANSI B (17 x 11)"
        # (the owner's: 32 sheets, front matter in roman numerals)
        self.rows = [[str(i), "Sheet title %d" % i, "1.0"] for i in range(32)]
        self.area, tb = room(self.p, self.s)
        self.free = RS.free_box(self.area, tb)

    def test_the_owners_contents_page_centered_bigger_and_clear_of_the_binding(self):
        page, = RS.pages(self.p, self.s, RS.CONTENTS_HEAD, self.rows)
        k = self.s.k()
        x0, y0, x1, y1 = [c / k for c in box(page)]
        # (bigger: its rows a little taller, its text half as tall again)
        h = {t.height / k for t in texts(page)}
        self.assertEqual(len(h), 1)
        h = h.pop()
        self.assertGreater(h, RS.TEXT_H * 1.4)
        self.assertLessEqual(h, RS.TEXT_H * RS.GROW + 1e-9)
        # (inside the free box, clear of the left side for binding)
        f = self.free
        self.assertGreaterEqual(x0, self.area[0] + RS.BIND - 1e-9)
        self.assertGreaterEqual(y0, f[1] - 1e-9)
        self.assertLessEqual(x1, f[2] + 1e-9)
        self.assertLessEqual(y1, f[3] + 1e-9)
        # (centered across the box it is drawn in, and up and down)
        inner = RS._table_box(self.area, f, (0.0, 0.0))
        self.assertAlmostEqual(x0 - inner[0], inner[2] - x1, places=6)
        self.assertAlmostEqual(y0 - inner[1], inner[3] - y1, places=6)
        # (its top row's texts stay inside their cells)
        for t in texts(page):
            b = t.bbox()
            self.assertGreaterEqual(b[0] / k, x0 - 1e-9)
            self.assertLessEqual(b[2] / k, x1 + 1e-9)

    def test_a_table_of_several_pages_keeps_the_usual_size_and_is_centered_across(self):
        rows = [[str(i), "Sheet title %d" % i, "1.0"] for i in range(200)]
        got = RS.pages(self.p, self.s, RS.CONTENTS_HEAD, rows)
        self.assertGreater(len(got), 1)
        k = self.s.k()
        inner = RS._table_box(self.area, self.free, (0.0, 1e9))
        # (every row the free box has room for on a page, the binding kept)
        self.assertEqual(inner[1:], self.free[1:])
        self.assertGreaterEqual(inner[0], self.area[0] + RS.BIND - 1e-9)
        for page in got:
            self.assertEqual({round(t.height / k, 9) for t in texts(page)}, {RS.TEXT_H})
            x0, _y0, x1, _y1 = [c / k for c in box(page)]
            self.assertAlmostEqual(x0 - inner[0], inner[2] - x1, places=6)
        # (every row listed once)
        listed = [t.text for page in got for t in texts(page) if t.text.startswith("Sheet")]
        self.assertEqual(len(listed), 200)

    def test_a_narrow_room_uses_all_of_it(self):
        # (a strip too narrow to leave the binding and air: the table drawn in the free box
        # as before)
        self.s.reserve = ("right", 14.181882352941175)
        area, tb = room(self.p, self.s)
        free = RS.free_box(area, tb)
        self.assertEqual(RS._table_box(area, free, (area[2] - area[0], 0.0)), free)

    def test_a_table_that_fitted_still_shows_every_cell_whole(self):
        # (columns as wide together as the free box less a little: no room for the margins;
        # drawn in the free box, every cell whole, as before)
        f = self.free
        cell = "X" * 30
        one = M.text_width(cell, RS.TEXT_H) + 2 * RS.PAD
        n = int((f[2] - f[0] - 0.2) / one)
        rest = (f[2] - f[0] - 0.2) - n * one - 2 * RS.PAD
        last = "X" * int(rest / M.text_width("X", RS.TEXT_H))
        cells = [cell] * n + [last]
        width = sum(M.text_width(c, RS.TEXT_H) + 2 * RS.PAD for c in cells)
        self.assertGreater(width, f[2] - f[0] - RS.BIND - RS.AIR)
        self.assertLess(width, f[2] - f[0])
        head = ["C%d" % i for i in range(len(cells))]
        page, = RS.pages(self.p, self.s, head, [cells])
        got = [t.text for t in texts(page)]
        self.assertEqual(got.count(cell), n)
        self.assertIn(last, got)

    def test_a_table_that_fits_one_page_stays_on_one_page(self):
        # (enlarged to fill the box's height exactly, the rows a page holds were worked out a
        # hair short, int() of 33.999...: the last row went onto a page of its own. A table of
        # contents on a panel sheet then took a second panel page, renumbering the panel
        # pages it lists, and it and the bill of materials never caught up: the battery,
        # seed 933, step 882)
        tried = 0
        for size in ("ANSI A (11 x 8.5)", "ANSI B (17 x 11)", "ANSI C (22 x 17)",
                     "ANSI D (34 x 22)"):
            self.s.size = size
            area, tb = room(self.p, self.s)
            free = RS.free_box(area, tb)
            fits = int((free[3] - free[1]) / RS.ROW_H) - 1
            for n in range(1, fits + 1):
                rows = [[str(i), "Sheet %d" % i, "1.0"] for i in range(n)]
                got = RS.pages(self.p, self.s, RS.CONTENTS_HEAD, rows)
                self.assertEqual(len(got), 1, "%d rows on %s" % (n, size))
                tried += 1
        self.assertGreater(tried, 100)


if __name__ == "__main__":
    unittest.main()
