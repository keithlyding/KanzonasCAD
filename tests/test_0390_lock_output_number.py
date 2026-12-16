"""A locked distribution output or tap number leaves its count to the wire it comes from (the
0.39 sweep, seed 11901, step 369: 1103A locked with Lock numbers, its feeder moved to 1107)."""
import unittest

from tests.util import window, type_in, by_base_point

from kanzonascad import commands as C
from kanzonascad import wirenums


class LockOutputNumberTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = False
        self.p = self.v.project
        self.p.settings["wire_digits"] = 3
        self.db = self.win.library.get("symbol", "Distribution block 4-way")
        with self.p.edit("page") as ed:
            ed.sheet_meta(self.v.sheet(), number="6")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def wire(self, *pts):
        self.v.run(C.WireCmd)
        type_in(self.v, *["%g,%g" % p for p in pts])
        if self.v.cmd is not None:
            type_in(self.v, "")

    def at(self, x, y):
        return [w for w in self.v.sheet().wires() if w.distance((x, y)) < 1e-6][0]

    def test_a_locked_output_keeps_its_feeder_number(self):
        self.v.run(C.InsertCmd, self.db, {})
        by_base_point(self.v)
        type_in(self.v, "5,6")
        self.wire((1, 6), (4.75, 6))
        for y in (6.375, 6.125):
            self.wire((5.25, y), (9, y))
        self.assertEqual(self.at(2, 6).num, "6001")
        self.assertEqual(self.at(8, 6.375).num, "6001A")
        s = self.v.sheet()
        with self.p.edit("Lock numbers") as ed:
            wirenums.set_locks(ed, s, [self.at(8, 6.375)], True)
        self.assertEqual((self.at(8, 6.375).num, self.at(8, 6.375).num_lock), ("6001A", True))
        self.assertEqual(self.at(2, 6).num, "6001")
        self.assertEqual(self.at(8, 6.125).num, "6001B")
        # (a wire drawn after it doesn't take 6001A's count either way: the next free one)
        self.wire((1, 2), (4, 2))
        self.assertEqual(self.at(2, 2).num, "6002")


if __name__ == "__main__":
    unittest.main()
