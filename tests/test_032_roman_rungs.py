"""Ladder rungs on a page numbered in Roman numerals (the long battery, 0.32, seed 6362): page ii
counted by its place in the project gave its rungs 200, 201..., as page 2's are, so a
reference to rung 201 named two places and the PDF's link went to the other one. A Roman
page's rungs are the page, then the rung from 00 (ii00, ii01...), as its wire numbers are."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M


class RomanRungsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.sch1 = self.v.sheet()
        self.pnl = self.add("panel", "Panel A", at=0)
        self.sch2 = self.add("schematic", "Two")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def add(self, kind, title, at=None):
        s = self.p.make_sheet(title, kind)
        with self.p.edit("add sheet") as ed:
            ed.add_sheet(s, at) if at is not None else ed.add_sheet(s)
        return s

    def ladder(self, s, rungs=3):
        with self.p.edit("ladder") as ed:
            lad = ed.add(s, M.Ladder((2.0, 9.0), (6.0, 9.0), rungs=rungs, spacing=0.5))
        return s.entities[lad.id]

    def test_roman_page_rungs_never_repeat_a_numbered_page(self):
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"panel_roman": True})
        # panel i, schematic 1, schematic 2: the second sheet in the project is page 1,
        # the third page 2
        self.assertEqual([self.p.sheet_number(s) for s in self.p.sheets], ["i", "1", "2"])
        self.ladder(self.pnl)
        two = self.ladder(self.sch2)
        lad = self.pnl.ladders()[0]
        self.assertEqual(lad.numbers(), ["i00", "i01", "i02"])
        self.assertEqual(two.numbers(), ["200", "201", "202"])
        # (and a second panel page, ii, where page 2's place in the project is)
        three = self.add("panel", "Panel B", at=1)
        self.assertEqual(self.p.sheet_number(three), "ii")
        self.ladder(three)
        got = [n for s in self.p.sheets for lad in s.ladders() for n in lad.numbers()]
        self.assertEqual(len(got), len(set(got)), got)
        self.assertEqual(three.ladders()[0].numbers(), ["ii00", "ii01", "ii02"])

    def test_numbered_pages_as_before(self):
        self.ladder(self.pnl)
        self.assertEqual(self.p.sheet_number(self.pnl), "1")
        self.assertEqual(self.pnl.ladders()[0].numbers(), ["100", "101", "102"])


    def test_a_typed_first_rung_keeps_the_page(self):
        # (a first rung typed, F 649, on page i: i649, i650..., as the page-dash style gives
        # 1-649; the battery, 0.32, seed 6362, step 751)
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"panel_roman": True})
        with self.p.edit("ladder") as ed:
            lad = ed.add(self.pnl, M.Ladder((2.0, 9.0), (6.0, 9.0), rungs=3, spacing=0.5,
                                            first=649))
        self.assertEqual(self.pnl.entities[lad.id].numbers(), ["i649", "i650", "i651"])

if __name__ == "__main__":
    unittest.main()
