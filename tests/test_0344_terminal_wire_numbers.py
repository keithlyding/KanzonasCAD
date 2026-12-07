"""Wires leaving a terminal take the number of the wire feeding it with -1, -2... (the owner,
Dec 7 2026: "I would like to be able to come off a tb and the wires be the feeder wire -1, -2,
-3, etc"; asked: through a second terminal nested, 8012-1a, as a tap off a tap; in the style
taps end in; a Project properties setting, on for new projects, a project from before keeping
numbers of their own)."""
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

    def test_new_projects_number_from_the_feeder_nested(self):
        self.assertEqual(wirenums.terminal_mode(self.p), "suffix")
        self.assertEqual(self.nums(self.chain()), ["101", "101-1", "101-1a"])

    def test_in_the_taps_style(self):
        with self.p.edit("style") as ed:
            ed.project_settings({"tap_style": "a"})
        self.assertEqual(self.nums(self.chain()), ["101", "101a", "101a1"])

    def test_several_terminals_off_one_feeder(self):
        """A feeder jumpered across two terminals (wires on one pin are one wire, one
        number): the wires leaving them are -1 and -2."""
        t1, t2 = self.terminal("6,5"), self.terminal("6,3")
        with self.p.edit("wires") as ed:
            ids = [ed.add(self.s, M.Wire([(2, 5), t1[0]])).id,
                   ed.add(self.s, M.Wire([t1[0], t2[0]])).id,
                   ed.add(self.s, M.Wire([t1[-1], (11, 5)])).id,
                   ed.add(self.s, M.Wire([t2[-1], (11, 3)])).id]
        got = self.nums(ids)
        self.assertEqual(got[:2], ["101", "101"])
        self.assertEqual(sorted(got[2:]), ["101-1", "101-2"])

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
