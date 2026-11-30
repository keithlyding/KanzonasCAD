"""Wire numbers past 99 and 999 wires on a page (the owner, Nov 30 2026: "If any Page has more
than 100 wires, it needs to prompt to ask for triple digits. If it has more than 1000 more, it
needs to ask for quadruple digits ... Start at 2, ask for 3, then 4").

A new project numbers wires with a two-digit count (601 on page 6). The 100th wire of a page
would be 6100, read back as page 61's count 00: numbering never gives it, leaves the wire
unnumbered, and the window asks once whether to switch the project to three digits (6001); past
999, to four (60001). Yes renumbers every wire numbering gave, its page and count kept, in one
Undo step; No leaves the new wires unnumbered and says so. A project saved before 0.31 keeps
three digits. Project properties, Schematic, Wire number digits sets it too."""

import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QComboBox, QDialog, QMessageBox

from tests.util import window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wirenums as WN
from kanzonascad import dialogs


class SplitMakeTest(unittest.TestCase):
    def test_widths(self):
        self.assertEqual(WN.make("6", 1, "", 2), "601")
        self.assertEqual(WN.make("6", 1, "", 3), "6001")
        self.assertEqual(WN.make("12", 7, "A", 4), "120007A")
        self.assertEqual(WN.split("601", 2), ("6", 1, ""))
        self.assertEqual(WN.split("6001", 3), ("6", 1, ""))
        self.assertEqual(WN.split("60001", 4), ("6", 1, ""))
        self.assertEqual(WN.split("601", 3), None)
        self.assertEqual(WN.split("1205B", 2), ("12", 5, "B"))
        # (why two digits can't go past 99: 6100 is page 61's)
        self.assertEqual(WN.split("6100", 2), ("61", 0, ""))

    def test_new_and_old_projects(self):
        self.assertEqual(WN.digits(M.Project.new()), 2)
        d = M.Project.new().to_dict()
        self.assertEqual(WN.digits(M.Project.from_dict(d)), 2)
        d["settings"].pop("wire_digits")                  # (saved before 0.31)
        self.assertEqual(WN.digits(M.Project.from_dict(d)), 3)


class OldProjectTest(unittest.TestCase):
    def test_an_old_project_opens_unchanged(self):
        p = M.Project.new()
        p.settings["wire_digits"] = 3
        s = p.sheets[0]
        with p.edit("wires") as ed:
            for i in range(5):
                ed.add(s, M.Wire([(1.0, 1.0 + i), (3.0, 1.0 + i)]))
            ed.add(s, M.Wire([(2.0, 1.0), (2.0, 0.5)]))           # (a tap off 1001)
        nums = sorted(w.num for w in s.wires())
        self.assertEqual(nums, ["1001", "1002", "1003", "1004", "1005", "1005-1"])
        d = p.to_dict()
        d["settings"].pop("wire_digits")
        path = os.path.join(tempfile.mkdtemp(), "old.kzcad")
        M.Project.from_dict(d).save(path, backups=0)
        q = M.Project.load(path)
        self.assertEqual(WN.digits(q), 3)
        with q.edit("one more") as ed:
            ed.add(q.sheets[0], M.Wire([(5.0, 1.0), (7.0, 1.0)]))
        self.assertEqual(sorted(w.num for w in q.sheets[0].wires()), nums + ["1006"])


class WireDigitsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.polar_on = self.v.ortho_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.asked = []
        self.answer = QMessageBox.No

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()

    def fill(self, n, sheet=None, y0=0.5):
        """n short wires of their own on sheet (this one), from y0 up, numbered as drawn:
        [ids]."""
        sheet = sheet or self.s
        with self.p.edit("wires") as ed:
            return [ed.add(sheet, M.Wire([(0.5 + (i % 40) * 0.3, y0 + (i // 40) * 0.2),
                                          (0.7 + (i % 40) * 0.3, y0 + (i // 40) * 0.2)])).id
                    for i in range(n)]

    def question(self, _parent, _title, text, *_a):
        self.asked.append(text)
        return self.answer

    def draw(self, a=(14.0, 10.0), b=(16.0, 10.0)):
        """A wire drawn as a person does: its id."""
        before = set(self.s.entities)
        with mock.patch.object(QMessageBox, "question", side_effect=self.question):
            self.v.run(C.WireCmd)
            type_in(self.v, "%g,%g" % a, "%g,%g" % b)
            if self.v.cmd is not None:
                self.v.cmd.enter()
        new = [i for i in self.s.entities if i not in before]
        self.assertEqual(len(new), 1)
        return new[0]

    def num(self, wid, sheet=None):
        return (sheet or self.s).entities[wid].num

    def all_nums(self):
        return [w.num for s in self.p.sheets for w in s.wires()]

    def test_a_new_project_counts_with_two_digits(self):
        ids = self.fill(3)
        self.assertEqual(sorted(self.num(i) for i in ids), ["101", "102", "103"])

    def test_the_100th_wire_no(self):
        ids = self.fill(99)
        self.assertEqual(max(self.num(i) for i in ids), "199")
        e = self.draw()
        self.assertIsNone(self.num(e))                      # (unnumbered, never 1100)
        self.assertEqual(len(self.asked), 1)
        self.assertIn("Switch the project to three-digit wire numbers?", self.asked[0])
        self.assertIn("101 to 199 are taken, and 1100 would read as a number of page 11",
                      self.asked[0])
        hist = self.win.cmdline.history.toPlainText()
        self.assertIn("No wire number left for page 1: every 2-digit count is taken", hist)
        self.assertIn("Wire number digits", hist)
        # (not asked again while the project is open: said again for the new wire)
        e2 = self.draw((14.0, 9.0), (16.0, 9.0))
        self.assertIsNone(self.num(e2))
        self.assertEqual(len(self.asked), 1)
        self.assertNotIn("1100", self.all_nums())
        self.assertEqual(WN.digits(self.p), 2)
        # (an edit elsewhere says nothing again: the wires left unnumbered aren't news)
        n_said = hist.count("No wire number left")
        with self.p.edit("another") as ed:
            s2 = self.p.make_sheet("Two")
            ed.add_sheet(s2)
        self.fill(1, s2)
        self.assertEqual(self.win.cmdline.history.toPlainText().count("No wire number left"),
                         n_said + 1)

    def test_the_100th_wire_yes(self):
        ids = self.fill(98)
        # a tap off 101, and a number typed (locked) that reads as page 1's 005 with three
        # digits (page 10's 05 with two), and one typed of this page's form
        with self.p.edit("tap and typed") as ed:
            tap = ed.add(self.s, M.Wire([(0.6, 0.5), (0.6, 0.3)])).id
            typed = ed.add(self.s, M.Wire([(1.0, 9.0), (3.0, 9.0)], num="1005",
                                          num_lock=True)).id
            mine = ed.add(self.s, M.Wire([(1.0, 9.5), (3.0, 9.5)], num="MAIN",
                                         num_lock=True)).id
        base = next(i for i in ids if self.num(tap).startswith(self.num(i) + "-"))
        was = {i: self.num(i) for i in ids}
        five = next(i for i in ids if was[i] == "105")
        self.fill(1, y0=8.0)                                # (199: the page full)
        steps = len(self.p.undo_stack)
        self.answer = QMessageBox.Yes
        e = self.draw()
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(WN.digits(self.p), 3)
        self.assertEqual(len(self.p.undo_stack), steps + 2)          # (drawn; then switched)
        for i in ids:
            if i != five:                                            # (page and count kept)
                self.assertEqual(self.num(i), "10" + was[i][1:])
        self.assertEqual(self.num(tap), self.num(base) + "-1")       # (follows its wire)
        self.assertEqual(self.num(typed), "1005")                    # (as typed)
        self.assertEqual(self.num(mine), "MAIN")
        self.assertNotEqual(self.num(five), "1005")                  # (its count held)
        self.assertEqual(self.num(e), "1100")
        nums = [n for n in self.all_nums() if n]
        self.assertEqual(len(nums), len(set(nums)))
        self.assertIn("Three-digit wire numbers", self.win.cmdline.history.toPlainText())
        # one Undo takes the switch back
        self.p.undo()
        self.assertEqual(WN.digits(self.p), 2)
        self.assertEqual({i: self.num(i) for i in ids}, was)
        self.assertEqual(self.num(tap), was[base] + "-1")
        self.assertIsNone(self.num(e))
        self.p.redo()
        # (the next in three digits: 1001-1099, 1100 and 105's new count taken)
        self.assertEqual(self.num(five), "1101")
        self.assertEqual(self.num(self.draw((14.0, 9.0), (16.0, 9.0))), "1102")

    def test_the_1000th_wire_asks_for_four(self):
        self.p.settings["wire_digits"] = 3
        ids = self.fill(999)
        was = {i: self.num(i) for i in ids}
        self.assertEqual(max(was.values()), "1999")
        self.answer = QMessageBox.Yes
        e = self.draw()
        self.assertEqual(len(self.asked), 1)
        self.assertIn("Switch the project to four-digit wire numbers?", self.asked[0])
        self.assertEqual(WN.digits(self.p), 4)
        self.assertEqual({i: self.num(i) for i in ids}, {i: "10" + n[1:] for i, n in was.items()})
        self.assertEqual(self.num(e), "11000")

    def test_four_digits_full_says_only(self):
        self.p.settings["wire_digits"] = 4
        self.p.wire_digits_declined = set()
        with self.p.edit("typed") as ed:
            for i in range(1, 10000):
                ed.add(self.s, M.Wire([(0.5 + (i % 100) * 0.1, 0.5 + (i // 100) * 0.1),
                                       (0.55 + (i % 100) * 0.1, 0.5 + (i // 100) * 0.1)],
                                      num=WN.make("1", i, "", 4), num_lock=True))
        e = self.draw()
        self.assertIsNone(self.num(e))
        self.assertEqual(self.asked, [])
        self.assertIn("every 4-digit count is taken", self.win.cmdline.history.toPlainText())

    def test_a_page_renumbered_onto_a_full_one(self):
        self.fill(99)
        with self.p.edit("two") as ed:
            s2 = self.p.make_sheet("Two")
            ed.add_sheet(s2)
        w2 = self.fill(1, s2)[0]
        self.assertEqual(self.num(w2, s2), "201")
        with mock.patch.object(QMessageBox, "question", side_effect=self.question):
            with self.p.edit("page") as ed:
                ed.sheet_meta(s2, number="1")
        self.assertEqual(len(self.asked), 1)
        self.assertIsNone(self.num(w2, s2))

    def props(self, width):
        def exec_(dlg):
            box = dlg.findChild(QComboBox, "wire_digits")
            box.setCurrentIndex(box.findData(width))
            return QDialog.Accepted
        warned = []
        with mock.patch.object(dialogs.QDialog, "exec", exec_), \
                mock.patch.object(QMessageBox, "warning",
                                  side_effect=lambda *a: warned.append(a[2])):
            self.win.project_properties(1)
        return warned

    def test_project_properties_both_ways(self):
        ids = self.fill(3)
        steps = len(self.p.undo_stack)
        self.assertEqual(self.props(4), [])
        self.assertEqual(len(self.p.undo_stack), steps + 1)
        self.assertEqual(sorted(self.num(i) for i in ids), ["10001", "10002", "10003"])
        self.assertEqual(self.props(2), [])
        self.assertEqual(sorted(self.num(i) for i in ids), ["101", "102", "103"])
        self.p.undo()
        self.assertEqual(sorted(self.num(i) for i in ids)[0], "10001")
        # past 99 wires on a page it can't go down to two: said, kept
        self.fill(100, y0=7.0)
        warned = self.props(2)
        self.assertEqual(len(warned), 1)
        self.assertIn("page 1", warned[0])
        self.assertEqual(WN.digits(self.p), 4)
        self.assertEqual(self.props(3), [])
        self.assertEqual(sorted(self.num(i) for i in ids)[0], "1001")


class BlankWiresTest(unittest.TestCase):
    def test_a_blank_wire_takes_no_count(self):
        """A wire left blank for the user to type (a copy of a typed number, 0.30.8: locked
        with no number) gets no count from numbering, so it doesn't stop Project properties
        going down to fewer digits: 99 numbered wires and a blank one fit two."""
        p = M.Project.new()
        p.settings["wire_digits"] = 3
        s = p.sheets[0]
        with p.edit("wires") as ed:
            ids = [ed.add(s, M.Wire([(0.5 + (i % 40) * 0.3, 0.5 + (i // 40) * 0.2),
                                     (0.7 + (i % 40) * 0.3, 0.5 + (i // 40) * 0.2)])).id
                   for i in range(99)]
            blank = ed.add(s, M.Wire([(1.0, 9.0), (3.0, 9.0)])).id
        with p.edit("blank") as ed:
            ed.change(s, s.entities[blank].copy(num=None, num_lock=True))
        self.assertEqual((s.entities[blank].num, s.entities[blank].num_lock), (None, True))
        self.assertEqual(WN.over(p, 2), [])
        with p.edit("two digits") as ed:
            WN.set_digits(ed, p, 2)
        self.assertEqual(sorted(s.entities[i].num for i in ids),
                         ["1%02d" % n for n in range(1, 100)])
        self.assertEqual((s.entities[blank].num, s.entities[blank].num_lock), (None, True))


if __name__ == "__main__":
    unittest.main()
