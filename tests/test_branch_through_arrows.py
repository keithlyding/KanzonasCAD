"""A terminal on a junction whose branch goes on through a destination or source arrow (the
owner's TB902, Dec 8 2026: TB902-2's branch, wire 21001, ends on a destination arrow from
ETH101's page; the terminal plan said it landed nowhere): the terminal plan, its holes and the
Device wiring list name what the wire lands on past the arrow's other half, on its sheet."""
import unittest

from tests import test_032_terminal_holes as TH

from kanzonascad import model as M
from kanzonascad import panelwiring
from kanzonascad import strips


class BranchThroughArrows(unittest.TestCase):
    setUp, tearDown = TH.TerminalHolesTest.setUp, TH.TerminalHolesTest.tearDown
    bus, termj = TH.TerminalHolesTest.bus, TH.TerminalHolesTest.termj

    def arrow(self, sheet, kind, name, at):
        lib = self.win.library.get("symbol", kind)
        with self.p.edit("arrow") as ed:
            d = M.ensure_block(ed, self.p, M.project_block(self.p, lib.name, "symbol") or lib)
            ins = M.Insert(d.name, (0.0, 0.0), 0.0, 1.0, False, {"TAG": name}, d)
            q = ins.pin_points()[0][1]
            return ed.add(sheet, ins.copy(pos=(at[0] - q[0], at[1] - q[1])))

    def test_the_landing_past_the_arrow(self):
        ws = self.bus(drops=(3.0, 5.0))
        # (a third drop ending on a destination arrow X1: its wire comes from another page)
        with self.p.edit("drop") as ed:
            ws.append(ed.add(self.s, M.Wire([(7.0, 8.0), (7.0, 4.0)])))
        self.arrow(self.s, "Destination arrow", "X1", (7.0, 4.0))
        with self.p.edit("page") as ed:
            other = ed.add_sheet(self.p.make_sheet("Other", "schematic"))
        lt = M.project_block(self.p, "Pilot light", "symbol")
        with self.p.edit("far") as ed:
            ins = M.Insert(lt.name, (0.0, 0.0), 0.0, 1.0, False, {"TAG": "LT9"}, lt)
            pts = sorted(pp for _n, pp in ins.pin_points())
            ed.add(other, ins.copy(pos=(4.0 - pts[0][0], 6.0 - pts[0][1])))
            ed.add(other, M.Wire([(2.0, 6.0), (4.0, 6.0)]))
        self.arrow(other, "Source arrow", "X1", (2.0, 6.0))
        self.termj(ws)
        rows = [r for r in strips.plan_rows(self.p) if r[0] == "TB5"]
        # (External to: the light past the arrow; its hole says it too)
        self.assertTrue(any("LT9:1" in r[5] for r in rows), rows)
        self.assertTrue(any("→ LT9:1" in r[8] for r in rows), rows)
        got = [r for r in panelwiring.rows(self.p) if r[0].startswith("TB5-") and r[6] == "LT9:1"]
        self.assertTrue(got, panelwiring.rows(self.p))


if __name__ == "__main__":
    unittest.main()
