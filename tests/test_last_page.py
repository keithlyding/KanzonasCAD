"""{Last page} in the title block (the owner, Dec 14 2026: front matter numbered i, ii, iii
reading "ii OF iii" and the drawings "12 OF 40"): the page number of the last sheet numbered
as this one is, Roman among the Roman pages, 1, 2, 3 among the others; {Last sheet} stays the
last sheet of all."""
import unittest

from kanzonascad import model as M
from kanzonascad import sheetframe as SF


class LastPageTest(unittest.TestCase):
    def setUp(self):
        self.p = p = M.Project.new()
        with p.edit("sheets") as ed:
            # a cover and notes in front (other sheets, numbered i, ii), then three drawings
            for t in ("Notes", "One", "Two", "Three"):
                ed.add_sheet(p.make_sheet(t))
            ed.project_settings({"other_roman": True})
        self.s = p.sheets
        with p.edit("kinds") as ed:
            for s in self.s[:2]:
                ed.sheet_meta(s, kind="other")

    def line(self, s):
        return SF.fill_fields("{Sheet} OF {Last page}", SF.field_values(self.p, s))

    def test_each_numbering_its_own_last(self):
        self.assertEqual([self.line(s) for s in self.s],
                         ["i OF ii", "ii OF ii", "1 OF 3", "2 OF 3", "3 OF 3"])
        # ({Last sheet} is the last sheet of all, as before)
        self.assertEqual(SF.field_values(self.p, self.s[0])["Last sheet"], "3")

    def test_follows_the_sheets(self):
        with self.p.edit("one more in front") as ed:
            s = self.p.make_sheet("Index")
            ed.add_sheet(s, 2)
            ed.sheet_meta(s, kind="other")
        self.assertEqual(self.line(self.p.sheets[0]), "i OF iii")
        self.assertEqual(self.line(self.p.sheets[-1]), "3 OF 3")
        # (a sheet's own choice: the last drawing numbered i, ii, iii too)
        with self.p.edit("own") as ed:
            ed.sheet_meta(self.p.sheets[-1], roman=True)
        self.assertEqual(self.line(self.p.sheets[0]), "i OF iv")
        self.assertEqual(self.line(self.p.sheets[3]), "1 OF 2")

    def test_none_roman(self):
        with self.p.edit("off") as ed:
            ed.project_settings({"other_roman": False})
        self.assertEqual(self.line(self.s[0]), "1 OF 5")

    def test_title_block_names(self):
        self.assertEqual(SF.tb_field("LASTPAGE"), "Last page")
        self.assertEqual(SF.tb_field("last_page"), "Last page")
        self.assertTrue(SF.is_auto_field("Last page"))
        self.assertEqual(SF.field_values(self.p, self.p.title_block)["Last page"], "")


if __name__ == "__main__":
    unittest.main()
