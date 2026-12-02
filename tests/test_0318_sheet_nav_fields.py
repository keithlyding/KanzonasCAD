"""Title block fields for the sheets around this one (the owner, Dec 2026: "next page and
previous page" in the title block, then {First sheet} and {Last sheet}): {Next sheet},
{Prev sheet} (or {Previous sheet}), {First sheet} and {Last sheet}, each the page number only,
empty where there is none. Panel sheets numbered i, ii count like any other sheet: {Sheets}
counts them, {Last sheet} gives the last sheet's number."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import sheetframe as SF


class SheetNavFieldsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        with self.p.edit("sheets") as ed:
            for t in ("Two", "Three", "Four"):
                ed.add_sheet(self.p.make_sheet(t))
        # (panel sheets numbered i and ii in front, then schematic sheets 1 and 2)
        for s, n in zip(self.p.sheets, ("i", "ii", "1", "2")):
            s.number = n
        self.s = self.p.sheets

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def nav(self, s):
        v = SF.field_values(self.p, s)
        return (v["Prev sheet"], v["Next sheet"], v["First sheet"], v["Last sheet"])

    def test_values(self):
        self.assertEqual(self.nav(self.s[0]), ("", "ii", "i", "2"))
        self.assertEqual(self.nav(self.s[1]), ("i", "1", "i", "2"))
        self.assertEqual(self.nav(self.s[2]), ("ii", "2", "i", "2"))
        self.assertEqual(self.nav(self.s[3]), ("1", "", "i", "2"))
        v = SF.field_values(self.p, self.s[2])
        self.assertEqual(v["Previous sheet"], "ii")
        self.assertEqual(v["Sheets"], "4")
        self.assertEqual(SF.fill_fields("{Sheet} OF {Last sheet}", v), "1 OF 2")
        # (none on the title block's own sheet)
        self.assertEqual(self.nav(self.p.title_block), ("", "", "", ""))

    def test_in_the_title_block(self):
        with self.p.edit("tb") as ed:
            ed.add(self.p.title_block, M.Text((1.0, 1.0), "<{Prev sheet}|{Next sheet}>", 0.1))
        texts = [e.text for e in SF.title_block_entities(self.p, self.s[1])
                 if isinstance(e, M.Text)]
        self.assertIn("<i|1>", texts)

    def test_positions_when_not_numbered(self):
        for s in self.s:
            s.number = None
        self.assertEqual(self.nav(self.s[1]), ("1", "3", "1", "4"))

    def test_not_asked_in_project_properties(self):
        for name in ("Next sheet", "Prev sheet", "Previous sheet", "First sheet",
                     "Last sheet"):
            self.assertTrue(SF.is_auto_field(name), name)

    def test_attribute_names(self):
        self.assertEqual(SF.tb_field("NEXTSHEET"), "Next sheet")
        self.assertEqual(SF.tb_field("prev_sheet"), "Prev sheet")
        self.assertEqual(SF.tb_field("FIRSTSHEET"), "First sheet")
        self.assertEqual(SF.tb_field("LASTSHEET"), "Last sheet")

    def test_drawn_frame_follows_the_order(self):
        # (sheets put in another order: sheet "1" keeps its own number, but its neighbors
        # change; the frame drawn and the one snapped to are kept by frame_sig, which must
        # change with them, or the old numbers stay on screen)
        before = SF.frame_sig(self.p, self.s[2])
        with self.p.edit("order") as ed:
            ed.move_sheet(0, 3)
        sheets = self.p.sheets
        self.assertEqual([self.p.sheet_number(s) for s in sheets], ["ii", "1", "2", "i"])
        self.assertEqual(self.nav(sheets[1]), ("ii", "2", "ii", "i"))
        self.assertNotEqual(SF.frame_sig(self.p, sheets[1]), before)


if __name__ == "__main__":
    unittest.main()
