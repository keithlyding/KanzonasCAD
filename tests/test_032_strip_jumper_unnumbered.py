"""A terminal with no number yet on the same wire's junction as a numbered one is on the
drawing's jumper too: numbered in the Terminal strips window, it shows the jumper that saving
gives it (the long battery, 0.32, seed 6391: terminals 10 and one not numbered on junctions of
one net, renumbered 4 and 5 in the window, showed no jumper, and OK kept a jumper [4, 5])."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import strips, wires


class UnnumberedOnDrawnJumperTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        self.term = lib.get("symbol", "Terminal")
        with self.p.edit("blocks") as ed:
            ed.block(self.p.blocks.get(self.term.name) or self.term)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def terminal(self, ed, at, num=None):
        """A terminal of strip TB3 (by its tag alone, no strip symbol: as the battery's) with
        its middle on the point at, along a level run."""
        defn = self.p.blocks[self.term.name]
        probe = M.Insert(self.term.name, (0.0, 0.0), defn=defn, attrs={})
        (_a, p), (_b, q) = probe.pin_points()
        mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        attrs = {"TAG": "TB3"}
        if num is not None:
            attrs["TERM"] = num
        return ed.add(self.s, M.Insert(self.term.name, (at[0] - mid[0], at[1] - mid[1]),
                                       defn=defn, attrs=attrs))

    def test_numbered_in_the_window_shows_the_jumper_it_keeps(self):
        with self.p.edit("drawing") as ed:
            # (two tees of one net: level runs at y 5 and 3, joined at x 5)
            for r in ([(2.0, 5.0), (8.0, 5.0)], [(2.0, 3.0), (8.0, 3.0)],
                      [(5.0, 5.0), (5.0, 3.0)]):
                ed.add(self.s, M.Wire(r))
            a = self.terminal(ed, (5.0, 5.0), num="10")
            b = self.terminal(ed, (5.0, 3.0))
        self.assertIsNotNone(wires.on_junction(self.s, self.s.entities[a.id]))
        self.assertIsNotNone(wires.on_junction(self.s, self.s.entities[b.id]))
        st = next(x for x in strips.find(self.p) if x.key == "tag:TB3")
        self.assertEqual(sorted(r.num for r in st.rows), ["", "10"])
        lay = strips.Layout(st)
        self.assertEqual(lay.jumper_names(), {})            # (one numbered: no jumper yet)
        lay.renumber(1)
        self.assertEqual(sorted(r["num"] for r in lay.rows), ["1", "2"])
        self.assertEqual(lay.jumper_names(), {0: "J1", 1: "J1"})
        shown = lay.jumpers()
        with self.p.edit("Terminal strips") as ed:
            strips.apply(ed, self.p, [lay])
        st = next(x for x in strips.find(self.p) if x.key == "tag:TB3")
        self.assertEqual(st.jumpers, shown)
        self.assertEqual(st.jumpers, [["1", "2"]])
        # (the drawing makes it: Remove jumper leaves it)
        lay = strips.Layout(st)
        self.assertEqual(lay.remove_jumper([0, 1]), 0)


if __name__ == "__main__":
    unittest.main()
