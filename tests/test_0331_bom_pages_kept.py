"""A bill of materials drawn again after an edit leaves the pages whose table came out the same
as they are (report_sheets._drawn_as): one part added to 2,000 took away and drew again all 63
pages, 0.5 s on main's Linux build of 0.33 (its speed budget, bom_sheet), where only the last
page had changed (only those two reports: the others clear their whole page). What the pages
show stays exactly what drawing them all again shows."""
import unittest

from kanzonascad import model as M
from kanzonascad import report_sheets


def strip(e):
    d = e.to_dict()
    d.pop("id", None)
    return d


class BomPagesKeptTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        fp = M.BlockDef("Base", "footprint", [M.Polyline([(0, 0), (1, 0), (1, 2)], True)])
        with self.p.edit("parts") as ed:
            ed.block(fp)
            for i in range(300):
                ed.add(self.s, M.Insert("Base", (i % 50 * 2, i // 50 * 3),
                                        defn=self.p.blocks["Base"],
                                        attrs={"TAG": "CR%03d" % i, "CAT": "C%03d" % i}))
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "bom")

    def pages(self):
        return [s for s in self.p.sheets if s.report == "bom"]

    def drawn(self):
        return [[strip(s.entities[i]) for i in s.report_ids] for s in self.pages()]

    def add(self, tag, cat):
        with self.p.edit("add") as ed:
            ed.add(self.s, M.Insert("Base", (300, 300), defn=self.p.blocks["Base"],
                                    attrs={"TAG": tag, "CAT": cat}))

    def test_a_part_at_the_end_leaves_the_pages_before(self):
        pages = self.pages()
        self.assertGreater(len(pages), 2)
        ids = [list(s.report_ids) for s in pages]
        before = self.drawn()
        self.add("CR999", "Z999")
        self.assertFalse(report_sheets.stale(self.p, "bom"))
        now = self.pages()
        self.assertEqual(len(now), len(pages))
        # (every page but the last as it was, its pieces the same ones)
        for k in range(len(pages) - 1):
            self.assertEqual(list(now[k].report_ids), ids[k], k)
        self.assertNotEqual(self.drawn()[-1], before[-1])
        self.assertIn("Z999", {e.get("text") for e in self.drawn()[-1]})

    def test_the_same_as_drawing_them_all_again(self):
        self.add("CR150A", "C150A")         # (in the middle: the pages after it move up)
        kept = self.drawn()
        for s in self.pages():
            s.report_ids = []               # (a page from before 0.32.3: drawn again whole)
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "bom")
        self.assertEqual(kept, self.drawn())

    def test_undo_puts_it_back(self):
        before = self.drawn()
        self.add("CR999", "Z999")
        self.p.undo()
        self.assertEqual(before, self.drawn())
        self.p.redo()
        self.assertIn("Z999", {e.get("text") for e in self.drawn()[-1]})

    def test_another_report_still_clears_its_page(self):
        # (the long battery, seed 6881: a pull sheet's page, its table the same, kept a line
        # drawn on it past its border; reports other than the table of contents and bill of
        # materials clear their whole page when drawn again)
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "materials")
        page = [s for s in self.p.sheets if s.report == "materials"][0]
        with self.p.edit("line") as ed:
            extra = ed.add(page, M.Line((-50, -50), (-40, -50)))
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "materials")
        page = [s for s in self.p.sheets if s.report == "materials"][0]
        self.assertNotIn(extra.id, page.entities)


if __name__ == "__main__":
    unittest.main()
