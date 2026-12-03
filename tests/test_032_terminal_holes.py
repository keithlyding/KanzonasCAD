"""Jumpered terminal groups with holes (0.32; the owner, Dec 2 2026: "the source wire would come
in the top hole, then all tbs would be jumpered together. However many holes are available is
how many connections can be made total"; "We can default to the first hole")."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import dupes
from kanzonascad import holes
from kanzonascad import model as M
from kanzonascad import panelwiring
from kanzonascad import reports
from kanzonascad import strips
from kanzonascad import wires


class TerminalHolesTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.msgs = []
        self.v.messaged.connect(self.msgs.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def holes_on_block(self, n):
        """The project's Terminal block with n holes (Block properties, Holes per terminal)."""
        tb = self.win.library.get("symbol", "Terminal")
        with self.p.edit("holes") as ed:
            d = M.ensure_block(ed, self.p, tb)
            ed.block(M.BlockDef.from_dict(dict(d.to_dict(), holes=n)))
        self.assertEqual(M.project_block(self.p, "Terminal", "symbol").holes, n)

    def bus(self, drops=(3.0, 5.0, 7.0, 9.0)):
        """A bus from 1 to 13 at y=8, its source a pilot light's pin on its left end, a drop
        to a pilot light of its own at each x."""
        lt = self.win.library.get("symbol", "Pilot light")
        out = []
        with self.p.edit("bus") as ed:
            d = M.ensure_block(ed, self.p, M.project_block(self.p, lt.name, "symbol") or lt)

            def light(tag, at, right):
                ins = M.Insert(d.name, (0.0, 0.0), 0.0, 1.0, False, {"TAG": tag}, d)
                pts = [pp for _n, pp in ins.pin_points()]
                q = max(pts) if right else min(pts)
                ed.add(self.s, ins.copy(pos=(at[0] - q[0], at[1] - q[1])))
            ed.add(self.s, M.Wire([(1.0, 8.0), (13.0, 8.0)]))
            light("LT0", (1.0, 8.0), True)
            for i, x in enumerate(drops):
                out.append(ed.add(self.s, M.Wire([(x, 8.0), (x, 4.0)])))
                light("LT%d" % (i + 1), (x, 4.0), False)
        return out

    def termj(self, ws, tag="TB5"):
        self.v.set_selection({w.id for w in ws})
        self.v.run(C.TerminalsOnJunctionsCmd)
        type_in(self.v, tag)
        self.v.cmd.enter()
        self.assertIsNone(self.v.cmd)

    def terms(self):
        out = [e for e in self.s.inserts() if wires.terminal_middle(e) is not None]
        return sorted(out, key=lambda e: wires.terminal_middle(e)[0])

    def test_three_holes_two_drops_a_terminal_and_the_source(self):
        self.holes_on_block(3)
        ws = self.bus()
        self.termj(ws)
        # (TB5-1: the source and two drops; TB5-2: the other two, a hole spare)
        self.assertEqual([e.attrs["TERM"] for e in self.terms()], ["1", "1", "2", "2"])
        self.assertEqual(dupes.terminals(self.p), {})       # (one terminal, two drops)
        self.assertTrue(any("2 terminal(s) of TB5 on 4 junction(s)" in m and
                            "3 hole(s) each" in m for m in self.msgs), self.msgs)
        g, = holes.groups(self.p)
        self.assertEqual(g.capacity, 6)
        self.assertEqual([x.hole for x in g.entries],
                         [("1", 1), ("1", 2), ("1", 3), ("2", 1), ("2", 2)])
        self.assertTrue(g.entries[0].source)
        self.assertEqual(g.over(), [])
        # (the plan: which wire in each hole)
        plan = {r[1]: r for r in strips.plan_rows(self.p)}
        one, two = plan["1"][8], plan["2"][8]
        self.assertTrue(one.startswith("1: ") and "(source)" in one.split(", 2: ")[0], one)
        self.assertIn("LT1:", one.split(", 2: ")[1])
        self.assertIn("3: spare", two)
        # (the count: five wires, three a terminal)
        rows, totals = reports.terminal_count_rows(self.p)
        self.assertEqual([r[2:4] + r[5:] for r in rows], [["2", "1", "3", "5"]])

    def test_too_many_wires_for_the_holes_is_said_and_marked(self):
        ws = self.bus()
        self.termj(ws)
        self.assertEqual([e.attrs["TERM"] for e in self.terms()], ["1", "2", "2", "3"])
        self.assertEqual(holes.over(self.p), {})
        # (TB5-3 renumbered 2: three drops on a 2-hole terminal, five wires for four holes)
        last = self.terms()[-1]
        with self.p.edit("renumber") as ed:
            ed.change(self.s, last.copy(attrs=dict(last.attrs, TERM="2")))
        self.assertEqual(holes.over(self.p), {"TB5 (1, 2)": (4, 5)})
        self.assertIn("TB5-2", dupes.terminals(self.p))     # (three places, two holes)
        self.assertTrue(any(b == self.terms()[-1].bbox() for b in dupes.marks(self.p, self.s)))
        text = dupes.describe(self.p, {}, {}, holes_over=holes.over(self.p))
        self.assertIn("umpered terminals TB5 (1, 2) have 4 hole(s) for 5 wires", text)

    def test_the_wiring_list_and_labels_name_the_hole(self):
        ws = self.bus((3.0, 5.0))
        self.termj(ws)
        rows = panelwiring.rows(self.p)
        tb = [r for r in rows if r[0].startswith("TB5-")]
        pins = sorted(r[1] for r in tb)
        self.assertIn("1 (hole 1)", pins)                    # (the source)
        self.assertIn("2 (hole 2)", pins)
        self.assertIn("2 (hole 1)", pins)
        self.assertIn("1 (jumper)", pins)                    # (the run, carried)
        g, = holes.groups(self.p)
        self.assertEqual(set(holes.by_terminal(self.p)),
                         {(self.s.id, e.id) for e in self.terms()})

    def test_holes_on_the_block_kept(self):
        d = M.BlockDef("T", pins=[{"name": "1", "pos": (0, 0)}], holes=4)
        self.assertEqual(M.BlockDef.from_dict(d.to_dict()).holes, 4)
        self.assertNotIn("holes", M.BlockDef("U").to_dict())
        self.assertEqual(holes.per_terminal(M.BlockDef("U")), 2)
        # (a terminal has a wire on each side at least: 1 hole reads as 2, battery seed 5703)
        self.assertEqual(holes.per_terminal(M.BlockDef("V", holes=1)), 2)


if __name__ == "__main__":
    unittest.main()
