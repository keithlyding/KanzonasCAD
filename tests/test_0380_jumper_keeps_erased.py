"""A jumper keeps the numbers of terminals erased from it (a terminal given such a number again
is on the jumper), and the Terminal strips window written back with nothing changed keeps them
too: it made a step dropping them. The sweep, 0.38, seed 11206, step 1455: TB3's jumper 1-2-3,
its 3 erased, became 1-2 on OK."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import strips


class JumperKeepsErasedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.ts = [self.terminal(y, n) for y, n in ((8, "1"), (7, "2"), (6, "3"))]
        self.window_ok(lambda lay: lay.add_jumper(list(range(3))))
        self.assertEqual(self.jumpers(), [["1", "2", "3"]])
        with self.p.edit("erase 3") as ed:
            ed.remove(self.s, self.ts[2].id)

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
            ed.change(self.s, t.copy(attrs=dict(t.attrs, TAG="TB5", TERM=num)))
        return self.s.entities[t.id]

    def window_ok(self, change=None):
        tb = next(x for x in strips.find(self.p) if x.tag == "TB5")
        lay = strips.Layout(tb)
        if change is not None:
            change(lay)
        with self.p.edit("Terminal strips") as ed:
            strips.apply(ed, self.p, [lay])
        return lay

    def jumpers(self):
        return strips.layout(self.p, next(x for x in strips.find(self.p)
                                          if x.tag == "TB5")).get("jumpers")

    def test_ok_with_nothing_changed_keeps_the_erased_number(self):
        n = len(self.p.undo_stack)
        self.window_ok()
        self.assertEqual(self.jumpers(), [["1", "2", "3"]])
        self.assertEqual(len(self.p.undo_stack), n)

    def test_a_terminal_numbered_3_again_is_on_the_jumper(self):
        self.window_ok()
        self.terminal(5, "3")
        tb = next(x for x in strips.find(self.p) if x.tag == "TB5")
        lay = strips.Layout(tb)
        on = {r["num"]: r["jumper"] for r in lay.rows}
        self.assertIsNotNone(on["3"])
        self.assertEqual(on["1"], on["3"])

    def test_the_jumper_taken_off_drops_it(self):
        def off(lay):
            lay.remove_jumper([0, 1])
        self.window_ok(off)
        self.assertFalse(self.jumpers())


if __name__ == "__main__":
    unittest.main()
