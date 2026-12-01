"""The battery's check that a page has no wire count left (BC.wire_page_full) reads numbers as
numbering does: a typed number with capital letters after the count (1510C, an outlet's off
1510) holds that count (the long battery, 0.31.3, seed 202611309, step 1954: page 15 had
every count but 10 taken, and 1510C typed; numbering rightly left a new wire unnumbered, and
the check, reading only plain numbers, called it a wire left out)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirenums


class PageFullSuffixTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_a_suffixed_number_holds_its_count(self):
        from tests import battery_checks as BC
        page = self.p.sheet_number(self.s)
        width = wirenums.digits(self.p)
        with self.p.edit("wires") as ed:
            for i in range(1, 10 ** width):
                if i != 10:
                    ed.add(self.s, M.Wire([(1.0, 0.1 * i), (2.0, 0.1 * i)],
                                          num=wirenums.make(page, i, "", width), num_lock=True))
        self.assertFalse(BC.wire_page_full(self.p, page))
        with self.p.edit("outlet") as ed:
            ed.add(self.s, M.Wire([(3.0, 1.0), (4.0, 1.0)],
                                  num=wirenums.make(page, 10, "C", width), num_lock=True))
        self.assertTrue(BC.wire_page_full(self.p, page))


if __name__ == "__main__":
    unittest.main()
