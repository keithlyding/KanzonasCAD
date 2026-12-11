"""Terminals on junctions (TERMJ; the owner, Dec 1 2026): a strip's terminals on many wire
junctions at once, numbered in order along the bus, jumpered by the strip. The owner's page
11: a bus feeding S1 of several drives through one jumpered strip, and S2 through another."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import strips
from kanzonascad import wires


class TerminalsOnJunctionsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        # (these check the feeding wire's and the terminal's numbers, the default for new
        # projects from 0.34.4 to 0.36.11; new projects number jumpered terminals since)
        self.p.settings["terminal_numbers"] = "suffix"
        self.msgs = []
        self.v.messaged.connect(self.msgs.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def bus(self, s=None, source_right=False):
        """A bus from 1 to 13 at y=8 (a pilot light's pin at its source end), drops to S1 at
        x = 3, 7, 11 and to S2 at x = 5, 9, 13 (the last one the bus's end: a corner, no
        junction). {"S1": [drop wires], "S2": [...]}"""
        s = s or self.s
        out = {"S1": [], "S2": []}
        with self.p.edit("page 11") as ed:
            ed.add(s, M.Wire([(1.0, 8.0), (13.0, 8.0)]))
            for x in (3.0, 7.0, 11.0):
                out["S1"].append(ed.add(s, M.Wire([(x, 8.0), (x, 4.0)])))
            for x in (5.0, 9.0):
                out["S2"].append(ed.add(s, M.Wire([(x, 8.0), (x, 2.0)])))
        # (the source: a pilot light's pin 1 on the bus's end, its other pin off the bus)
        lt = self.win.library.get("symbol", "Pilot light")
        self.v.run(C.InsertCmd, lt, {"TAG": "LT1"})
        type_in(self.v, *(("13,8",) if source_right else ("F", "1,8")))
        return out

    def run_on(self, ws, tag, start=None):
        self.v.set_selection({w.id for w in ws})
        self.v.run(C.TerminalsOnJunctionsCmd)
        type_in(self.v, tag)
        if start is None:
            self.v.cmd.enter()
        else:
            type_in(self.v, str(start))
        self.assertIsNone(self.v.cmd)

    def terminals(self, tag=None):
        out = [e for e in self.s.inserts() if wires.terminal_middle(e) is not None and
               (tag is None or e.attrs.get("TAG") == tag)]
        return sorted(out, key=lambda e: int(e.attrs["TERM"]))

    def middle(self, e):
        return tuple(round(c, 9) for c in wires.terminal_middle(e))

    def test_page_11_two_strips(self):
        d = self.bus()
        before = sorted((w.id, tuple(map(tuple, w.points)), w.num) for w in self.s.wires())
        self.run_on(d["S1"], "TB5")
        self.run_on(d["S2"], "TB6")
        t5, t6 = self.terminals("TB5"), self.terminals("TB6")
        # numbered along the bus from its source (the left end)
        self.assertEqual([self.middle(e) for e in t5], [(3.0, 8.0), (7.0, 8.0), (11.0, 8.0)])
        # (two holes a terminal, 0.32: the source and the first drop in TB5-1, the next two
        # drops in TB5-2's holes)
        self.assertEqual([e.attrs["TERM"] for e in t5], ["1", "2", "2"])
        self.assertEqual([self.middle(e) for e in t6], [(5.0, 8.0), (9.0, 8.0)])
        for e in t5 + t6:
            self.assertIsNotNone(wires.on_junction(self.s, e))
        # nothing cut; no dot left under them. Each drop is numbered from the bus and its
        # terminal's number (0.34.4, the owner: "tb902-11 needs to be 2011-11"); along the bus
        # TB5-1, TB6-1, TB5-2, TB6-2, TB5-2, a number already given taking a letter
        after = sorted((w.id, tuple(map(tuple, w.points)), w.num) for w in self.s.wires())
        self.assertEqual([a[:2] for a in after], [b[:2] for b in before])
        by_x = {a[1][0][0]: a[2] for a in after if a[1][0][0] == a[1][1][0]}
        self.assertEqual([by_x[x] for x in (3.0, 5.0, 7.0, 9.0, 11.0)],
                         ["101-1", "101-1a", "101-2", "101-2a", "101-2b"])
        self.assertEqual([a[2] for a in after if a[1][0][1] == a[1][1][1]], ["101"])
        self.assertEqual(wires.junctions(self.s), [])
        # each strip's terminals jumpered
        got = {st.tag: st.jumpers for st in strips.find(self.p)}
        self.assertEqual(got["TB5"], [["1", "2"]])
        self.assertEqual(got["TB6"], [["1", "2"]])
        # (without the jumpers worked out, for the strips' tags and numbers alone: the same
        # strips and numbers, faster; the self-test's "speed budget (UDTs)", 0.31.8)
        fast = {st.tag: ([r.num for r in st.rows], st.jumpers)
                for st in strips.find(self.p, wires=False, jumpers=False)}
        self.assertEqual({t: rows for t, (rows, _j) in fast.items()},
                         {st.tag: [r.num for r in st.rows] for st in strips.find(self.p)})
        self.assertEqual(fast["TB5"][1], [])
        self.assertTrue(any("2 terminal(s) of TB5 on 3 junction(s)" in m for m in self.msgs),
                        self.msgs)
        # one Undo step each
        self.p.undo()
        self.assertEqual(self.terminals("TB6"), [])
        self.assertEqual(len(self.terminals("TB5")), 3)

    def test_a_jumper_the_drawing_makes_stays(self):
        """Terminal strips: Remove jumper leaves a jumper the drawing makes (its terminals on
        one wire), saying why in the window; one added by hand still comes off (the owner, Dec
        2026: "refuse because it's needed"; the battery, seed 582, step 97: the window showed
        none, and the strip had it back from the drawing)."""
        from kanzonascad import strip_window
        d = self.bus()
        self.run_on(d["S1"], "TB5")
        self.run_on(d["S2"], "TB6")
        dlg = strip_window.StripEditorDialog(self.win, self.p)
        try:
            tags = [st.tag for st in dlg.found]
            dlg.list.setCurrentRow(tags.index("TB5"))
            lay = dlg.layout_of(dlg.cur)
            dlg.pick([0, 1])
            dlg.remove_jumper()
            # (TB5-1 and TB5-2: three drops in two 2-hole terminals, 0.32)
            self.assertEqual(lay.jumpers(), [["1", "2"]])
            self.assertIn("TB5-1, TB5-2", dlg.note.text())
            self.assertFalse(dlg.changed())
            # (a spare jumpered to them by hand: that one comes off)
            dlg.fill([lay.add_spare(1)])
            dlg.pick([1, 2])
            dlg.add_jumper()
            self.assertEqual(lay.jumpers(), [["1", "2", "3"]])
            dlg.pick([2])
            dlg.remove_jumper()
            self.assertEqual(lay.jumpers(), [["1", "2"]])
            self.assertEqual(dlg.note.text(), "")
        finally:
            dlg.reject()

    def test_the_drawings_jumper_isnt_removed_in_the_window(self):
        # (the battery, seed 91212: Remove jumper on them changed the window, OK made no
        # step, the drawing jumpering them again)
        d = self.bus()
        self.run_on(d["S1"], "TB5")
        st = next(x for x in strips.find(self.p) if x.tag == "TB5")
        lay = strips.Layout(st)
        self.assertEqual(lay.remove_jumper(range(len(lay.rows))), 0)
        self.assertEqual(lay.state(), lay.start)

    def test_a_strip_before_it_with_none_jumpered(self):
        # (a strip earlier in the list with no terminal on a junction: the later one's
        # jumper still found; 0.31.8's draft lost it, main's battery seed 582, step 62)
        d = self.bus()
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"),
                   {"TAG": "TB1", "TERM": "1"})
        type_in(self.v, "20,20")
        self.assertIsNone(self.v.cmd)
        self.run_on(d["S1"], "TB5")
        got = {st.tag: st.jumpers for st in strips.find(self.p)}
        self.assertEqual(got["TB1"], [])
        self.assertEqual(got["TB5"], [["1", "2"]])

    def test_numbered_from_the_source_end(self):
        d = self.bus(source_right=True)
        self.run_on(d["S1"], "TB5")
        self.assertEqual([self.middle(e) for e in self.terminals("TB5")],
                         [(11.0, 8.0), (7.0, 8.0), (3.0, 8.0)])

    def test_typed_start_passes_over_taken_numbers(self):
        d = self.bus()
        self.run_on(d["S1"][:1], "TB5", start=4)
        self.run_on(d["S1"][1:] + d["S2"], "TB5", start=3)
        # (the wire has TB5-4 already: the new drops start on terminals of their own, two to
        # a terminal, 0.32)
        self.assertEqual([(e.attrs["TERM"], self.middle(e)) for e in self.terminals("TB5")],
                         [("3", (5.0, 8.0)), ("3", (7.0, 8.0)), ("4", (3.0, 8.0)),
                          ("5", (9.0, 8.0)), ("5", (11.0, 8.0))])

    def test_junction_with_a_terminal_left_alone(self):
        d = self.bus()
        self.run_on(d["S1"], "TB5")
        # (again: every junction has one, so it stops there)
        self.v.set_selection({w.id for w in d["S1"]})
        self.v.run(C.TerminalsOnJunctionsCmd)
        self.assertIsNone(self.v.cmd)
        self.assertEqual(len(self.terminals()), 3)
        self.assertTrue(any("branches off a junction without a terminal" in m
                            for m in self.msgs))

    def test_the_run_selected_alone_gives_nothing(self):
        self.bus()
        run = [w for w in self.s.wires() if w.points[0] == (1.0, 8.0) and
               w.points[-1] == (13.0, 8.0)]
        self.v.set_selection({w.id for w in run})
        self.v.run(C.TerminalsOnJunctionsCmd)
        self.assertIsNone(self.v.cmd)
        self.assertEqual(self.terminals(), [])

    def test_other_sheets_by_wire_number(self):
        self.bus()
        other = self.p.make_sheet("Two")
        with self.p.edit("sheet") as ed:
            ed.add_sheet(other)
        self.v.show_sheet(other.id)
        self.bus(other)
        num = next(w.num for w in other.wires() if w.points[0] == (1.0, 8.0))
        asked = []

        def ask(project, here):
            asked.append(here)
            return [self.s, other], [num.split("-")[0]]
        self.win.ask_junction_sheets = ask
        self.v.set_selection(set())
        self.v.run(C.TerminalsOnJunctionsCmd)
        type_in(self.v, "L", "TB7")
        self.v.cmd.enter()
        self.assertIsNone(self.v.cmd)
        self.assertEqual(asked, [other])
        on_other = [e for e in other.inserts() if wires.terminal_middle(e) is not None]
        self.assertEqual(len(on_other), 5)          # (every junction on that wire there)
        # (and only on that wire on the first sheet: its own bus numbered otherwise)
        first = [e for e in self.s.inserts() if wires.terminal_middle(e) is not None]
        own = {w.num for w in self.s.wires()}
        self.assertEqual(len(first), 5 if num.split("-")[0] in own else 0)
        # (numbered on from one sheet to the next, two holes a terminal: the source and a drop
        # in the first of each wire's, then two drops a terminal, 0.32)
        nums = sorted({int(e.attrs["TERM"]) for e in first + on_other})
        self.assertEqual(nums, list(range(1, len(nums) + 1)))
        for e in first + on_other:
            same = [x for x in first + on_other if x.attrs["TERM"] == e.attrs["TERM"]]
            self.assertLessEqual(len(same), 2)


if __name__ == "__main__":
    unittest.main()
