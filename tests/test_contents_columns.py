"""A long table of contents runs in columns side by side before it takes another page (the
owner, Dec 14 2026: "If the TOC gets too long, instead of adding a new page, insert another
column to the right")."""
import unittest

from kanzonascad import model as M
from kanzonascad import report_sheets as RS
from kanzonascad.scalefit import room


def texts(page):
    return [e for e in page if isinstance(e, M.Text)]


def plain(got):
    """Pages' pieces as values, their ids left out."""
    out = []
    for page in got:
        out.append([])
        for e in page:
            d = e.to_dict()
            d.pop("id", None)
            out[-1].append(d)
    return out


def columns(page, k):
    """[[row texts top to bottom]] of each column, left to right, by its header's place."""
    heads = sorted(t.pos[0] for t in texts(page) if t.text == "Page")
    out = [[] for _ in heads]
    for t in sorted(texts(page), key=lambda t: -t.pos[1]):
        if t.text in RS.CONTENTS_HEAD or not t.text.startswith("Sheet"):
            continue
        i = max(j for j, a in enumerate(heads) if a <= t.pos[0] + 1e-9)
        out[i].append(t.text)
    return out


class ColumnsTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project()
        self.s = self.p.make_sheet("Contents")
        self.s.size = "ANSI B (17 x 11)"
        self.k = self.s.k()

    def rows(self, n):
        return [[str(i + 1), "Sheet title %d" % (i + 1), ""] for i in range(n)]

    def test_seventy_sheets_on_one_page_in_two_columns(self):
        rows = self.rows(70)
        got = RS.pages(self.p, self.s, RS.CONTENTS_HEAD, rows, columns=True)
        self.assertEqual(len(got), 1)
        cols = columns(got[0], self.k)
        # (shared out evenly, read down the first column, then the second)
        self.assertEqual([len(c) for c in cols], [35, 35])
        self.assertEqual(cols[0] + cols[1], [r[1] for r in rows])
        # (side by side, apart, inside the room the page leaves)
        lines = [e for e in got[0] if isinstance(e, M.Line)]
        area, tb = room(self.p, self.s)
        free = RS.free_box(area, tb)
        for e in lines:
            b = [c / self.k for c in e.bbox()]
            self.assertGreaterEqual(b[0], free[0] - 1e-9)
            self.assertLessEqual(b[2], free[2] + 1e-9)
            self.assertGreaterEqual(b[1], free[1] - 1e-9)
            self.assertLessEqual(b[3], free[3] + 1e-9)
        heads = [t for t in texts(got[0]) if t.text == "Revision"]
        firsts = sorted(t.pos[0] for t in texts(got[0]) if t.text == "Page")
        self.assertGreater(firsts[1], max(t.bbox()[2] for t in texts(got[0])
                                          if t.pos[0] < firsts[1]))
        self.assertEqual(len(heads), 2)

    def test_past_a_page_of_columns_the_next_page(self):
        rows = self.rows(400)
        got = RS.pages(self.p, self.s, RS.CONTENTS_HEAD, rows, columns=True)
        one_column = RS.pages(self.p, self.s, RS.CONTENTS_HEAD, rows)
        self.assertGreater(len(got), 1)
        self.assertLess(len(got), len(one_column))
        # (every full page holds as many columns as the first, every row once, in order)
        full = len(columns(got[0], self.k))
        self.assertGreater(full, 1)
        listed = []
        for page in got:
            cols = columns(page, self.k)
            if page is not got[-1]:
                self.assertEqual(len(cols), full)
            for c in cols:
                listed += c
        self.assertEqual(listed, [r[1] for r in rows])

    def test_a_short_table_stays_one_column(self):
        rows = self.rows(20)
        got = RS.pages(self.p, self.s, RS.CONTENTS_HEAD, rows, columns=True)
        self.assertEqual(len(got), 1)
        self.assertEqual(len(columns(got[0], self.k)), 1)
        self.assertEqual(plain(got), plain(RS.pages(self.p, self.s, RS.CONTENTS_HEAD, rows)))

    def test_the_project_s_table_of_contents_and_no_other_report(self):
        # (through Report sheet: forty sheets on one contents page, where they took two)
        p = M.Project()
        with p.edit("Sheets") as ed:
            for i in range(40):
                s = p.make_sheet("Sheet %d" % (i + 1))
                s.size = "ANSI B (17 x 11)"
                ed.add_sheet(s, len(p.sheets))
        with p.edit("Report sheet") as ed:
            RS.update(ed, p, "contents")
        tocs = [s for s in p.sheets if s.report == "contents"]
        self.assertEqual(len(tocs), 1)
        heads = [e for e in tocs[0].entities.values()
                 if isinstance(e, M.Text) and e.text == "Page"]
        self.assertEqual(len(heads), 2)
        # (another report long past a page keeps one column a page)
        head = ["Wire", "From", "To"]
        rows = [["%d" % (1000 + i), "K%d" % i, "M%d" % i] for i in range(100)]
        q = p.make_sheet("Wires")
        q.size = "ANSI B (17 x 11)"
        got = RS.pages(p, q, head, rows)
        self.assertTrue(all(sum(1 for t in texts(g) if t.text == "Wire") == 1 for g in got))


if __name__ == "__main__":
    unittest.main()
