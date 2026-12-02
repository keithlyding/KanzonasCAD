"""Terminal strip list (the owner, Dec 2 2026, on 0.31.9): each pin shows its own wire's
number, so terminals on junctions show the run's number and the branch's tap number (they
showed the joined wires' first number on both pins, 10004 / 10004); and a terminal block of
several poles ("Terminal 3 phase w PE", TB201) is listed a row per pole (it showed one row, its
two outer pins)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import reports


class TerminalListTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_each_pin_its_own_wire_on_junctions(self):
        with self.p.edit("tap numbers") as ed:
            ed.project_settings({"tap_numbers": "suffix"})
        with self.p.edit("bus") as ed:
            ed.add(self.s, M.Wire([(1.0, 8.0), (13.0, 8.0)]))
            for x in (3.0, 7.0):
                ed.add(self.s, M.Wire([(x, 8.0), (x, 4.0)]))
        self.v.set_selection({w.id for w in self.s.wires() if w.points[0][1] != w.points[-1][1]})
        self.v.run(C.TerminalsOnJunctionsCmd)
        type_in(self.v, "TB1")
        self.v.cmd.enter()
        self.assertIsNone(self.v.cmd)
        run = [w.num for w in self.s.wires() if w.points[0][1] == w.points[-1][1]]
        drops = sorted(w.num for w in self.s.wires() if w.points[0][1] != w.points[-1][1])
        rows = [r for r in reports.terminal_rows(self.p) if r[0] == "TB1"]
        self.assertEqual(len(rows), 2, rows)
        self.assertEqual({r[2] for r in rows}, set(run))
        self.assertEqual(sorted(r[3] for r in rows), drops)
        self.assertNotIn(run[0], [r[3] for r in rows])

    def test_a_row_per_pole(self):
        pins = [("L1", (-0.25, 0.5)), ("T1", (0.25, 0.5)), ("L2", (-0.25, 0.25)),
                ("T2", (0.25, 0.25)), ("L3", (-0.25, 0.0)), ("T3", (0.25, 0.0)),
                ("PE", (-0.25, -0.25)), ("PE2", (0.25, -0.25))]
        d = M.BlockDef("Terminal 3 phase w PE", "symbol",
                       [M.Polyline([(-0.2, -0.4), (0.2, -0.4), (0.2, 0.6), (-0.2, 0.6)], True)],
                       pins=[{"name": n, "pos": q} for n, q in pins],
                       attr_texts=[{"attr": "TERM", "pos": (0.0, -0.5), "height": 0.07}])
        with self.p.edit("block") as ed:
            ed.block(d)
            ed.add(self.s, M.Insert(d.name, (10.0, 5.0), 0.0, 1.0, False,
                                    {"TAG": "TB201", "TERM": "7"}, self.p.blocks[d.name], 0.1))
            for n, (x, y) in pins:
                out = -1.0 if x < 0 else 1.0
                ed.add(self.s, M.Wire([(10.0 + x, 5.0 + y), (10.0 + x + out, 5.0 + y)]))
        rows = [r for r in reports.terminal_rows(self.p) if r[0] == "TB201"]
        # (each pole its own number from 0.31.16, counting on from TERM 7)
        self.assertEqual([r[1] for r in rows], ["7 (L1-T1)", "8 (L2-T2)", "9 (L3-T3)",
                                         "10 (PE-PE2)"])
        num = {}
        for w in self.s.wires():
            num[w.points[0]] = w.num
        for r, (left, right) in zip(rows, [(0, 1), (2, 3), (4, 5), (6, 7)]):
            q = lambda i: (10.0 + pins[i][1][0], 5.0 + pins[i][1][1])
            self.assertEqual((r[2], r[3]), (num[q(left)], num[q(right)]), r)

    def test_poles_in_the_blocks_pin_order(self):
        # (as the owner's "Terminal 3 phase w PE": 1 and 2 at the bottom of the block, PE at
        # the top, turned 270 on the sheet: listed 1-2 first, as its maker numbered them)
        pins = [("1", (-0.03125, 0.0)), ("2", (0.03125, 0.0)), ("3", (-0.03125, 0.5)),
                ("4", (0.03125, 0.5)), ("5", (-0.03125, 1.0)), ("6", (0.03125, 1.0)),
                ("PE1", (-0.03125, 1.5)), ("PE2", (0.03125, 1.5))]
        d = M.BlockDef("Terminal 3 phase w PE", "symbol",
                       [M.Polyline([(-0.1, -0.1), (0.1, -0.1), (0.1, 1.6), (-0.1, 1.6)], True)],
                       pins=[{"name": n, "pos": q} for n, q in pins],
                       attr_texts=[{"attr": "TERM", "pos": (0.0, -0.2), "height": 0.07}])
        with self.p.edit("block") as ed:
            ed.block(d)
            ed.add(self.s, M.Insert(d.name, (10.0, 5.0), 270.0, 1.0, False,
                                    {"TAG": "TB201", "TERM": "1"}, self.p.blocks[d.name], 0.1))
        # (each pole its own number from 0.31.16, counting on from TERM: the owner, Dec 2 2026)
        self.assertEqual([r[1] for r in reports.terminal_rows(self.p)],
                         ["1 (1-2)", "2 (3-4)", "3 (5-6)", "4 (PE1-PE2)"])

    def test_two_pin_terminal_as_before(self):
        d = self.win.library.get("symbol", "Terminal")
        with self.p.edit("t") as ed:
            ed.add(self.s, M.Insert("Terminal", (5.0, 5.0), 0.0, 1.0, False,
                                    {"TAG": "TB1", "TERM": "3"}, d, 0.1))
        self.assertEqual([r[:4] for r in reports.terminal_rows(self.p)], [["TB1", "3", "", ""]])


if __name__ == "__main__":
    unittest.main()
