"""A table of contents or bill of materials that needs fewer pages after an edit takes away the
pages it no longer needs, but a page with something of yours drawn on it stays, as a page of its
own: only the list's pieces go (the sweep, 0.36, seed 9107: devices retagged, the bill of
materials a page shorter, and the 51 devices placed on its last page went with it)."""
import unittest

from kanzonascad import model as M
from kanzonascad import report_sheets


class ListPageKeptTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        fp = M.BlockDef("Base", "footprint", [M.Polyline([(0, 0), (1, 0), (1, 2)], True)])
        with self.p.edit("parts") as ed:
            ed.block(fp)
            self.parts = [ed.add(self.s, M.Insert(
                "Base", (i % 50 * 2, i // 50 * 3), defn=self.p.blocks["Base"],
                attrs={"TAG": "CR%03d" % i, "CAT": "C%03d" % i})) for i in range(300)]
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "bom")

    def pages(self):
        return [s for s in self.p.sheets if s.report == "bom"]

    def state(self):
        # (each sheet with its objects by id: undo puts them back, not in their order)
        out = []
        for s in self.p.sheets:
            d = s.to_dict()
            d["entities"] = sorted(d.get("entities", []), key=lambda e: e["id"])
            out.append(d)
        return out

    def shorten(self):
        with self.p.edit("delete") as ed:
            for e in self.parts[20:]:
                ed.remove(self.s, e.id)
        self.assertFalse(report_sheets.stale(self.p, "bom"))

    def test_a_page_with_your_drawing_stays(self):
        pages = self.pages()
        self.assertGreater(len(pages), 2)
        last = pages[-1]
        drew = list(last.report_ids)
        with self.p.edit("mine") as ed:
            line = ed.add(last, M.Line((1.0, 1.0), (5.0, 1.0)))
        self.shorten()
        self.assertEqual(len(self.pages()), 1)
        self.assertIn(last, self.p.sheets)                  # (the page stays)
        self.assertEqual(last.report, "")                   # (no longer the list's)
        self.assertEqual(last.report_ids, [])
        self.assertIn(line.id, last.entities)               # (with your line)
        self.assertFalse(set(drew) & set(last.entities))    # (the list's pieces gone)
        # (and the other pages it no longer needs, with nothing of yours, are taken away)
        for s in pages[1:-1]:
            self.assertNotIn(s, self.p.sheets)

    def test_undo_puts_the_list_page_back(self):
        last = self.pages()[-1]
        with self.p.edit("mine") as ed:
            ed.add(last, M.Line((1.0, 1.0), (5.0, 1.0)))
        before = self.state()
        self.shorten()
        self.p.undo()
        self.assertEqual(before, self.state())

    def test_a_page_with_only_the_list_is_taken_away(self):
        last = self.pages()[-1]
        self.shorten()
        self.assertNotIn(last, self.p.sheets)


if __name__ == "__main__":
    unittest.main()
