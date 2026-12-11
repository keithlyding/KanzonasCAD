"""A wire leaving a terminal chooses, in its Wire number window, how it is numbered: as the
project says, from the terminal (the feeding wire's number and the terminal's, 9016-1), or a
new number of its own (the owner, Dec 11 2026: "Shouldn't I be able to select if I want this as
a new wire number or to be -1?"). The choice is kept with the wire, through renumbering,
saving and opening, and Project properties can put every wire back to the project's."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wirenums


class TerminalNumberPerWireTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def wired(self, mode):
        with self.p.edit("mode") as ed:
            ed.project_settings({"terminal_numbers": mode})
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Terminal"), {})
        type_in(self.v, "6,5")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        t = list(self.s.inserts())[-1]
        with self.p.edit("number") as ed:
            ed.change(self.s, t.copy(attrs=dict(t.attrs, TAG="TB903", TERM="1")))
        t = self.s.entities[t.id]
        q = sorted(q for _n, q in t.pin_points())
        with self.p.edit("wires") as ed:
            a = ed.add(self.s, M.Wire([(2, 5), q[0]]))
            b = ed.add(self.s, M.Wire([q[-1], (12, 5)]))
        return a.id, b.id

    def answer(self, wid, choice, typed=None):
        asked = []

        def ask(num, tap_of=None, own="", locked=False):
            asked.append((num, tap_of, own, self.win._asking_term))
            return (num if typed is None else typed), choice, locked
        self.win.ask_wire_number = ask
        self.win.edit_wire_number(self.s.entities[wid])
        return asked[0]

    def num(self, wid):
        return self.s.entities[wid].num

    def test_a_new_number_where_the_project_numbers_from_the_terminal(self):
        a, b = self.wired("suffix")
        self.assertEqual(self.num(b), self.num(a) + "-1")
        _n, tap_of, own, term = self.answer(b, "own")
        self.assertIsNone(tap_of)
        self.assertEqual(own, "")
        self.assertEqual(term, ("TB903-1", self.num(a), "suffix", False))
        self.assertTrue(self.s.entities[b].own_num)
        self.assertNotIn("-", self.num(b))
        self.assertNotEqual(self.num(b), self.num(a))
        self.p.undo()
        self.assertEqual(self.num(b), self.num(a) + "-1")

    def test_from_the_terminal_where_the_project_gives_numbers_of_their_own(self):
        a, b = self.wired("own")
        self.assertNotIn("-", self.num(b))
        self.answer(b, "term")
        self.assertTrue(self.s.entities[b].from_term)
        self.assertEqual(self.num(b), self.num(a) + "-1")
        # (kept through saving and opening, and through renumbering)
        back = M.Project.from_dict(self.p.to_dict())
        self.assertTrue(back.sheets[0].entities[b].from_term)
        with self.p.edit("renumber") as ed:
            wirenums.sync(ed, self.p)
        self.assertEqual(self.num(b), self.num(a) + "-1")

    def test_the_wire_chosen_leaves_whichever_is_first(self):
        # (the feeding wire is the first in the numbering order; the one asked to be numbered
        # from the terminal leaves it, though it comes first)
        a, b = self.wired("own")
        self.answer(a, "term")
        self.assertEqual(self.num(a), self.num(b) + "-1")

    def test_a_number_of_its_own_on_the_feeding_wire(self):
        # (chosen on the wire feeding the terminal: the one on the other side isn't numbered
        # from it either)
        a, b = self.wired("suffix")
        self.answer(a, "own")
        self.assertNotIn("-", self.num(b))
        self.assertNotIn("-", self.num(a))
        self.assertNotEqual(self.num(a), self.num(b))

    def test_back_to_the_project(self):
        a, b = self.wired("suffix")
        self.answer(b, "own")
        self.assertTrue(self.s.entities[b].own_num)
        _n, _t, own, _term = self.answer(b, "")
        self.assertEqual(own, "own")
        self.assertFalse(self.s.entities[b].own_num)
        self.assertEqual(self.num(b), self.num(a) + "-1")

    def test_the_window_offers_the_choice(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QComboBox
        from kanzonascad.dialogs import wire_number_dialog
        seen = []

        def pick():
            dlg = APP.activeModalWidget()
            box = dlg.findChild(QComboBox, "term_num")
            seen.append([box.itemText(i) for i in range(box.count())])
            box.setCurrentIndex(box.findData("own"))
            dlg.accept()
        QTimer.singleShot(0, pick)
        got = wire_number_dialog(self.win, "9016-1",
                                 term=("TB903-1", "9016", "suffix", False))
        self.assertEqual(got[:2], ("9016-1", "own"))
        self.assertEqual(seen[0], [
            "As the project numbers them: from the terminal (9016-1)",
            "From the terminal: the feeding wire's and the terminal's (9016-1)",
            "A new number of its own"])

    def test_a_wire_on_no_terminal_isnt_asked(self):
        with self.p.edit("wire") as ed:
            w = ed.add(self.s, M.Wire([(2, 9), (8, 9)]))
        self.assertIsNone(wirenums.terminal_left(self.s, self.s.entities[w.id]))


if __name__ == "__main__":
    unittest.main()
