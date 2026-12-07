"""The terminal plan and the Terminal strips window: a terminal block of several poles as a
terminal per pole (the owner, Dec 6 2026: TB201, one "Terminal 3 phase w PE" symbol, was one
row numbered "?" in the terminal plan, its first pin's wire as the internal side and its last
pin's as the external one, the other wires left out; the terminal strip list and the device
wiring list already gave each pole a row of its own, 0.31.13 and 0.31.16)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import reports, strip_window, strips


class TerminalPlanPolesTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s = self.v.sheet()
        lib = self.win.library
        pins = [("1", (-0.5, 0.0)), ("2", (0.5, 0.0)), ("3", (-0.5, -0.5)), ("4", (0.5, -0.5)),
                ("5", (-0.5, -1.0)), ("6", (0.5, -1.0)), ("PE1", (-0.5, -1.5)),
                ("PE2", (0.5, -1.5))]
        self.d = M.BlockDef("Terminal 3 phase w PE", "symbol",
                            [M.Polyline([(-0.3, 0.2), (0.3, 0.2), (0.3, -1.7), (-0.3, -1.7)],
                                        True)],
                            pins=[{"name": n, "pos": q} for n, q in pins],
                            attr_texts=[{"attr": "TERM", "pos": (0.0, 0.4), "height": 0.07}])
        cb, mo, gd, term = (lib.get("symbol", n) for n in (
            "Circuit breaker 3-pole", "Motor 3-phase", "Ground", "Terminal"))
        self.term = term
        with self.p.edit("setup") as ed:
            for b in (self.d, cb, mo, gd, term):
                ed.block(b)
            self.tb = ed.add(self.s, M.Insert(self.d.name, (10.0, 5.0), 0.0, 1.0, False,
                                              {"TAG": "TB201"}, self.p.blocks[self.d.name],
                                              0.1))
            # a breaker into the block's left pins, a motor out of its right ones, PE to ground
            ed.add(self.s, M.Insert(cb.name, (8.0, 4.5), 0.0, 1.0, False, {"TAG": "CB201"},
                                    self.p.blocks[cb.name], 0.1))
            ed.add(self.s, M.Insert(mo.name, (12.25, 4.5), 0.0, 1.0, False, {"TAG": "M201"},
                                    self.p.blocks[mo.name], 0.1))
            ed.add(self.s, M.Insert(gd.name, (8.5, 3.0), 0.0, 1.0, False, {},
                                    self.p.blocks[gd.name], 0.1))
            ed.add(self.s, M.Insert(gd.name, (11.5, 3.0), 0.0, 1.0, False, {},
                                    self.p.blocks[gd.name], 0.1))
            for y in (5.0, 4.5, 4.0):
                ed.add(self.s, M.Wire([(8.25, y), (9.5, y)]))
                ed.add(self.s, M.Wire([(10.5, y), (12.0, y)]))
            ed.add(self.s, M.Wire([(8.5, 3.0), (8.5, 3.5), (9.5, 3.5)]))
            ed.add(self.s, M.Wire([(10.5, 3.5), (11.5, 3.5), (11.5, 3.0)]))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def wires_on(self, pin):
        q = dict(self.s.entities[self.tb.id].pin_points())[pin]
        return [w.num for w in self.s.wires() if w.touches(q, 1e-6)]

    def plan(self):
        return [r for r in strips.plan_rows(self.p) if r[0] == "TB201"]

    def test_a_row_per_pole(self):
        rows = self.plan()
        self.assertEqual([r[1] for r in rows],
                         ["1 (1-2)", "2 (3-4)", "3 (5-6)", "4 (PE1-PE2)"])
        for r, (left, right) in zip(rows, [("1", "2"), ("3", "4"), ("5", "6"),
                                            ("PE1", "PE2")]):
            self.assertEqual(r[2].split(", "), self.wires_on(left), r)
            self.assertEqual(r[4].split(", "), self.wires_on(right), r)
        self.assertEqual([r[3] for r in rows], ["CB201:T1", "CB201:T2", "CB201:T3", "Ground:1"])
        self.assertEqual([r[5] for r in rows], ["M201:T1", "M201:T2", "M201:T3", "Ground:1"])
        # (the same terminals, in the same order, as the terminal strip list)
        self.assertEqual([r[1] for r in rows],
                         [r[1] for r in reports.terminal_rows(self.p) if r[0] == "TB201"])

    def test_numbers_typed_for_the_poles(self):
        with self.p.edit("numbers") as ed:
            cur = self.s.entities[self.tb.id]
            ed.change(self.s, cur.copy(attrs=dict(
                cur.attrs, TERMS=reports.parse_pole_numbers(cur, "5, 6, 7, 8"))))
        self.assertEqual([r[1] for r in self.plan()],
                         ["5 (1-2)", "6 (3-4)", "7 (5-6)", "8 (PE1-PE2)"])

    def test_strips_window_renumbers_the_poles(self):
        # (Terminal strips, Renumber from 11: the block's poles 11 to 14, in its TERMS, one
        # step that Undo takes back)
        before = dict(self.s.entities[self.tb.id].attrs)

        def answer(dlg):
            i = next(k for k, st in enumerate(dlg.found) if st.tag == "TB201")
            dlg.list.setCurrentRow(i)
            self.assertEqual([dlg.table.item(k, 0).text() for k in range(dlg.table.rowCount())],
                             ["1", "2", "3", "4"])
            dlg.start.setValue(11)
            dlg.pick([0])
            dlg.buttons["renumber"].click()
            return strip_window.QDialog.Accepted
        real = strip_window.StripEditorDialog.exec
        strip_window.StripEditorDialog.exec = answer
        try:
            self.win.terminal_strips()
        finally:
            strip_window.StripEditorDialog.exec = real
        got = self.s.entities[self.tb.id]
        self.assertEqual(reports.pole_numbers(got), ["11", "12", "13", "14"])
        self.assertEqual(got.attrs.get("TERM"), "11")
        self.assertEqual([r[1] for r in self.plan()],
                         ["11 (1-2)", "12 (3-4)", "13 (5-6)", "14 (PE1-PE2)"])
        self.p.undo()
        self.assertEqual(self.s.entities[self.tb.id].attrs, before)

    def test_two_pin_terminals_as_before(self):
        with self.p.edit("terminals") as ed:
            for i in range(2):
                ed.add(self.s, M.Insert(self.term.name, (20.0, 5.0 - i), 0.0, 1.0, False,
                                        {"TAG": "TB9", "TERM": str(i + 1)},
                                        self.p.blocks[self.term.name], 0.1))
        rows = [r for r in strips.plan_rows(self.p) if r[0] == "TB9"]
        self.assertEqual([r[1] for r in rows], ["1", "2"])


if __name__ == "__main__":
    unittest.main()
