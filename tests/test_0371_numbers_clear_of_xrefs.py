"""Wire numbers kept clear of cross-references (the owner, Dec 12 2026: "We need to make wire
numbers try to avoid other things if at all possible. In this case, it's covering a cross
reference"): a contact's cross-reference is worked out, not an object on the sheet, and a wire
number went over it as if nothing were there."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirenums, xrefs


def overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


class NumbersClearOfXrefsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        self.shown = xrefs.shown

    def tearDown(self):
        xrefs.shown = self.shown
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def label_of(self, w):
        w = self.s.entities[w.id]
        got = [t for t in wirenums.labels(self.p, self.s) if t.text == w.num]
        self.assertEqual(len(got), 1)
        return got[0]

    def test_a_number_moves_off_a_cross_reference_where_it_went(self):
        with self.p.edit("x") as ed:
            w = ed.add(self.s, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
        where = self.label_of(w)
        # (a cross-reference shown just where the number went, as a contact's on the rung
        # above shows it under the contact)
        ref = (where.pos[0], where.pos[1] + where.height * 0.5, "2-F10", where.height)
        xrefs.shown = lambda project, sheet: [ref] if sheet is self.s else []
        with self.p.edit("y") as ed:        # (anything changed: the labels worked out again)
            ed.add(self.s, M.Line((8.0, 8.0), (8.5, 8.0)))
        t = self.label_of(w)
        box = xrefs.text_item(ref).bbox()
        self.assertTrue(overlap(where.bbox(), box))
        self.assertFalse(overlap(t.bbox(), box), "the number is still on the cross-reference")
        self.assertEqual(wirenums.label_leaders(self.p, self.s), [])     # (room beside it)

    def test_a_cross_reference_coming_moves_the_number_with_nothing_on_this_sheet_changed(self):
        # (another sheet's change brings a cross-reference here: the number moves off it)
        with self.p.edit("x") as ed:
            w = ed.add(self.s, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
        where = self.label_of(w)
        ref = (where.pos[0], where.pos[1] + where.height * 0.5, "2-F10", where.height)
        xrefs.shown = lambda project, sheet: [ref] if sheet is self.s else []
        self.assertFalse(overlap(self.label_of(w).bbox(), xrefs.text_item(ref).bbox()))


if __name__ == "__main__":
    unittest.main()
