"""Wires leaving a terminal take the number of the wire feeding it, a dash and the terminal's
number (the owner, Dec 7 2026: "I would like to be able to come off a tb and the wires be the
feeder wire -1, -2, -3, etc", then "whatever terminal it lands on needs to be the -wire number.
For example, tb902-11 needs to be 2011-11", his drawing: 10004 into TB1001-22, 10004-22 out;
TB902-31 on a junction of 2011, its branch 2011-31). Through a second terminal its number too,
2011-31-4; a terminal with no number yet -1, -2 as taps end. A Project properties setting, on
for new projects, a project from before keeping numbers of their own."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import reports
from kanzonascad import wirenums


class TerminalWireNumbersTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        # (these check the feeding wire's and the terminal's numbers, the default for new
        # projects from 0.34.4 to 0.36.11; new projects number jumpered terminals since)
        self.p.settings["terminal_numbers"] = "suffix"

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def terminal(self, at, num=None):
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"), {})
        type_in(self.v, at)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        t = [e for e in self.s.inserts()][-1]
        if num is not None:
            with self.p.edit("number") as ed:
                ed.change(self.s, t.copy(attrs=dict(t.attrs, TAG="TB1", TERM=num)))
            t = self.s.entities[t.id]
        return sorted(q for _n, q in t.pin_points())

    def numbered_chain(self, a="11", b="4"):
        t1, t2 = self.terminal("6,5", a), self.terminal("9,5", b)
        with self.p.edit("wires") as ed:
            ws = [ed.add(self.s, M.Wire([(2, 5), t1[0]])),
                  ed.add(self.s, M.Wire([t1[-1], t2[0]])),
                  ed.add(self.s, M.Wire([t2[-1], (13, 5)]))]
        return [w.id for w in ws]

    def chain(self):
        """A wire into a terminal, one on to a second terminal, one out: their wires."""
        t1, t2 = self.terminal("6,5"), self.terminal("9,5")
        with self.p.edit("wires") as ed:
            ws = [ed.add(self.s, M.Wire([(2, 5), t1[0]])),
                  ed.add(self.s, M.Wire([t1[-1], t2[0]])),
                  ed.add(self.s, M.Wire([t2[-1], (13, 5)]))]
        return [w.id for w in ws]

    def nums(self, ids):
        return [self.s.entities[i].num for i in ids]

    def test_the_feeders_number_and_the_terminals(self):
        self.assertEqual(wirenums.terminal_mode(self.p), "suffix")
        # (through a second terminal: the first wire's number and the last terminal's, "should
        # follow the last tb": 2011 through TB902-11 and TB903-4, 2011-11 and 2011-4)
        self.assertEqual(self.nums(self.numbered_chain()), ["101", "101-11", "101-4"])

    def test_two_terminals_of_one_number_in_a_row(self):
        nums = self.nums(self.numbered_chain("5", "5"))
        self.assertEqual(nums[0], "101")
        self.assertEqual(sorted(nums[1:]), ["101-5", "101-5a"])

    def test_a_number_typed_between_terminals_feeds_the_next(self):
        ids = self.numbered_chain()
        with self.p.edit("typed") as ed:
            wirenums.set_number(ed, self.p, self.s, self.s.entities[ids[1]], "555")
        self.assertEqual(self.nums(ids), ["101", "555", "555-4"])

    def test_a_terminal_renumbered_renumbers_its_wire(self):
        ids = self.numbered_chain()
        t = [e for e in self.s.inserts() if e.attrs.get("TERM") == "11"][0]
        with self.p.edit("renumber") as ed:
            ed.change(self.s, t.copy(attrs=dict(t.attrs, TERM="12")))
        self.assertEqual(self.nums(ids), ["101", "101-12", "101-4"])
        t = [e for e in self.s.inserts() if e.attrs.get("TERM") == "4"][0]
        with self.p.edit("renumber") as ed:
            ed.change(self.s, t.copy(attrs=dict(t.attrs, TERM="7")))
        self.assertEqual(self.nums(ids), ["101", "101-12", "101-7"])

    def test_on_a_junction_the_branch(self):
        """TB902-31 on a junction of 2011's run: its branch is 2011-31, the run stays one
        number (taps numbered from the wire, or numbers of their own)."""
        for taps in ("suffix", "own"):
            with self.p.edit("taps") as ed:
                ed.project_settings({"tap_numbers": taps})
            with self.p.edit("tee") as ed:
                run = ed.add(self.s, M.Wire([(2, 3), (8, 3)])).id
                br = ed.add(self.s, M.Wire([(5, 3), (5, 1)])).id
            self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"), {})
            type_in(self.v, "5,3")
            while self.v.cmd is not None:
                self.v.cmd.enter()
            t = [e for e in self.s.inserts()][-1]
            with self.p.edit("number") as ed:
                ed.change(self.s, t.copy(attrs=dict(t.attrs, TAG="TB902", TERM="31")))
            run_n = self.s.entities[run].num
            self.assertEqual(self.nums([br]), [run_n + "-31"], taps)
            self.p.undo()
            self.p.undo()
            self.p.undo()

    def test_on_a_junction_with_no_number_the_branch_as_taps_are(self):
        """A terminal with no number on a junction changes no number: taps of their own keep
        theirs (the battery, seed 722: 3016 became 3015-1), taps numbered off the wire keep
        -1."""
        for taps, want in (("own", lambda r, b: b != r and not b.startswith(r + "-")),
                           ("suffix", lambda r, b: b == r + "-1")):
            with self.p.edit("taps") as ed:
                ed.project_settings({"tap_numbers": taps})
            with self.p.edit("tee") as ed:
                run = ed.add(self.s, M.Wire([(2, 3), (8, 3)])).id
                br = ed.add(self.s, M.Wire([(5, 3), (5, 1)])).id
            before = self.nums([run, br])
            self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"), {})
            type_in(self.v, "5,3")
            while self.v.cmd is not None:
                self.v.cmd.enter()
            t = [e for e in self.s.inserts()][-1]
            self.assertFalse((t.attrs.get("TERM") or "").strip(), taps)
            self.assertEqual(self.nums([run, br]), before, taps)
            self.assertTrue(want(*before), (taps, before))
            self.p.undo()
            self.p.undo()
            self.p.undo()

    def test_unnumbered_terminals_as_taps_end(self):
        self.assertEqual(self.nums(self.chain()), ["101", "101-1", "101-1a"])

    def test_in_the_taps_style(self):
        with self.p.edit("style") as ed:
            ed.project_settings({"tap_style": "a"})
        self.assertEqual(self.nums(self.chain()), ["101", "101a", "101a1"])

    def test_several_terminals_off_one_feeder(self):
        """A feeder jumpered across two terminals (wires on one pin are one wire, one
        number): the wires leaving them take their terminals' numbers."""
        t1, t2 = self.terminal("6,5", "3"), self.terminal("6,3", "5")
        with self.p.edit("wires") as ed:
            ids = [ed.add(self.s, M.Wire([(2, 5), t1[0]])).id,
                   ed.add(self.s, M.Wire([t1[0], t2[0]])).id,
                   ed.add(self.s, M.Wire([t1[-1], (11, 5)])).id,
                   ed.add(self.s, M.Wire([t2[-1], (11, 3)])).id]
        got = self.nums(ids)
        self.assertEqual(got[:2], ["101", "101"])
        self.assertEqual(sorted(got[2:]), ["101-3", "101-5"])

    def test_a_wire_leaving_and_tapping_back_onto_its_feeder(self):
        """A wire out of a terminal tapping back onto the one into it: one net already, the
        tap numbered from the wire it taps as ever, its Terminal count row headed by that
        wire (the battery, seed 34404: numbered from each other both ways, the row was
        headed by the -1)."""
        t1 = self.terminal("6,5")
        with self.p.edit("wires") as ed:
            ids = [ed.add(self.s, M.Wire([t1[-1], (10, 5), (10, 4), (4, 4), (4, 5)])).id,
                   ed.add(self.s, M.Wire([(7, 2), (1, 2), (1, 5), t1[0]])).id]
        self.assertEqual(self.nums(ids), ["101-1", "101"])
        rows, _tot = reports.terminal_count_rows(self.p)
        self.assertEqual([r[:2] for r in rows], [["101", "101-1"]])

    def test_off_numbers_of_their_own(self):
        ids = self.chain()
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"terminal_numbers": "own"})
        self.assertEqual(self.nums(ids), ["101", "102", "103"])
        self.p.undo()
        self.assertEqual(self.nums(ids), ["101", "101-1", "101-1a"])

    def test_a_project_from_before_keeps_its_numbers(self):
        d = M.Project.new().to_dict()
        del d["settings"]["terminal_numbers"]
        self.assertEqual(M.Project.from_dict(d).settings["terminal_numbers"], "own")

    def test_a_typed_number_stays(self):
        ids = self.chain()
        w = self.s.entities[ids[1]]
        with self.p.edit("typed") as ed:
            wirenums.set_number(ed, self.p, self.s, w, "555")
        self.assertEqual(self.nums(ids), ["101", "555", "555-1"])

    def test_terminal_count_leaves_them_out(self):
        self.chain()
        self.assertEqual(reports.terminal_count_rows(self.p), ([], (0, 0)))


if __name__ == "__main__":
    unittest.main()
