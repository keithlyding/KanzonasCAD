"""Two terminals' outputs shorted together at a junction (a wire leaving one terminal drawn
onto the run leaving another): each is numbered from its terminal, 101-1 and 102-1, and
Terminal count doesn't list the second as the first's tap (it did: "303-1's taps 304-1",
the battery, seed 36997, a grip dragging one onto the other)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import reports


class ShortedOutputsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        # (the outputs numbered from their terminals, the mode this tests: new projects number
        # them so only on a jumper from 0.36.12)
        self.p.settings["terminal_numbers"] = "suffix"

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def terminal(self, at):
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"), {})
        type_in(self.v, at)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        t = [e for e in self.s.inserts()][-1]
        return sorted(q for _n, q in t.pin_points())

    def test_the_second_output_is_no_tap_of_the_first(self):
        t1, t2 = self.terminal("6,5"), self.terminal("6,7")
        with self.p.edit("wires") as ed:
            ed.add(self.s, M.Wire([(2, 5), t1[0]]))
            ed.add(self.s, M.Wire([(2, 7), t2[0]]))
            a1 = ed.add(self.s, M.Wire([t1[-1], (8, 5)]))
            ed.add(self.s, M.Wire([(8, 5), (10, 5)]))
            b = ed.add(self.s, M.Wire([t2[-1], (8, 7), (8, 5)]))
        a_num, b_num = self.s.entities[a1.id].num, self.s.entities[b.id].num
        self.assertNotEqual(a_num, b_num)
        self.assertTrue(b_num.endswith("-1") and a_num.endswith("-1"), (a_num, b_num))
        rows = reports.terminal_count_rows(self.p)[0]
        for r in rows:
            self.assertNotIn(b_num, r[1].split(", ") if r[0] == a_num else [], r)
            self.assertNotIn(a_num, r[1].split(", ") if r[0] == b_num else [], r)


if __name__ == "__main__":
    unittest.main()
