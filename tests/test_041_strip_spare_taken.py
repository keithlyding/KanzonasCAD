"""A spare terminal whose number a terminal drawn later takes is no spare (reading the strip
leaves it out), and the Terminal strips window written back with nothing else changed makes no
step: it made one dropping the spare from the settings, which changed nothing to see. The
sweep, 0.41, seed 14409, step 918: TB1's spares 7 and 8, new terminals given 7 and 8, then
jumpered with terminals already on that jumper."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import strips


class SpareTakenTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.terminal(8, "1")
        self.terminal(7, "2")
        # (two spares, 3 and 4, kept in the settings)
        self.window_ok(lambda lay: (lay.add_spare(), lay.add_spare()))
        self.assertEqual(self.kept().get("spares"), ["3", "4"])
        self.terminal(6, "3")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def terminal(self, y, num):
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"), {})
        type_in(self.v, "6,%g" % y)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        t = list(self.s.inserts())[-1]
        with self.p.edit("number") as ed:
            ed.change(self.s, t.copy(attrs=dict(t.attrs, TAG="TB1", TERM=num)))
        return self.s.entities[t.id]

    def strip(self):
        return next(x for x in strips.find(self.p) if x.tag == "TB1")

    def window_ok(self, change=None):
        lay = strips.Layout(self.strip())
        if change is not None:
            change(lay)
        with self.p.edit("Terminal strips") as ed:
            strips.apply(ed, self.p, [lay])
        return lay

    def kept(self):
        return strips.layout(self.p, self.strip())

    def test_the_drawn_3_is_no_spare(self):
        rows = {r.num: r.spare for r in self.strip().rows}
        self.assertEqual(rows, {"1": False, "2": False, "3": False, "4": True})

    def test_ok_with_nothing_changed_makes_no_step(self):
        n = len(self.p.undo_stack)
        self.window_ok()
        self.assertEqual(len(self.p.undo_stack), n)
        self.assertEqual({r.num: r.spare for r in self.strip().rows},
                         {"1": False, "2": False, "3": False, "4": True})

    def test_a_real_change_writes_the_spares_as_they_are(self):
        self.window_ok(lambda lay: lay.add_jumper([0, 1]))
        self.assertEqual(self.kept().get("spares"), ["4"])
        self.assertEqual(self.kept().get("jumpers"), [["1", "2"]])


if __name__ == "__main__":
    unittest.main()
