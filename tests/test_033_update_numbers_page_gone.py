"""Update numbers and cross-references with a page of the bill of materials among its sheets,
that page taken away in the same step (the list drawn again shorter): it says what it did on the
sheets left, not raising for the one gone (the sweep, 0.33, seed 7610: the list went from three
pages to two and the message asked for the third's page number). A sheet chosen that is no
longer in the project is left out."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import tags


class PageGoneTest(unittest.TestCase):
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

    def test_a_page_taken_away_by_the_update(self):
        real = tags.renumber_sheet

        def renumber(ed, project, sheet, **kw):
            # (the parts made fewer in the same step, so the list needs one page: standing for
            # whatever makes it shorter)
            if sheet is self.s:
                for e in list(sheet.inserts())[5:]:
                    ed.remove(sheet, e.id)
            return real(ed, project, sheet, **kw)
        o = {"tags": True, "wires": False, "xrefs": False, "renumber": True,
             "sheets": list(self.p.sheets)}
        self.win.ask_update_numbers = lambda project, sheet: o
        tags.renumber_sheet = renumber
        try:
            self.win.update_numbers()
        finally:
            tags.renumber_sheet = real
            self.win.__dict__.pop("ask_update_numbers", None)
        self.assertNotIn(self.pages[-1], self.p.sheets)
        self.assertEqual(self.p.undo_stack[-1].name, "Update numbers and cross-references")
        # (run again with the same answer, the page gone still among its sheets: left out)
        n = len(self.p.undo_stack)
        self.win.ask_update_numbers = lambda project, sheet: o
        try:
            self.win.update_numbers()
        finally:
            self.win.__dict__.pop("ask_update_numbers", None)
        self.assertLessEqual(len(self.p.undo_stack), n + 1)


if __name__ == "__main__":
    unittest.main()
