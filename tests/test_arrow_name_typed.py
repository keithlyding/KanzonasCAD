"""A name typed for a source or destination arrow (the Properties panel's Tag, or its
attributes window) is kept, or numbers the wire: never put back silently (the nightly battery,
0.26, seed 202611263, step 1005: a destination arrow linked by hand to its source was given
CR942 in the Properties panel and still read 1048, its source's name; a source arrow given a
name read 1076, a new number for its wire).

A destination arrow linked by hand follows its source arrow's name, so a name typed for it
drops that link: it is then paired by its name, as Automatic in its attributes window pairs it.
A source arrow on a numbered wire is named by the wire's number (the owner, 0.18.6): a name
typed for it is the wire's new number, as typed on the wire (the owner, Nov 27 2026: "Renumber
the wire"): locked, the cross-reference question when another wire has it, its destinations
following, one step."""
import unittest

from PySide6.QtWidgets import QComboBox, QDialog

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import wirenums
from kanzonascad.wirenums import ARROWS

SRC, DST = ARROWS


class ArrowNameTypedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.lib = self.win.library
        with self.p.edit("sheets") as ed:
            ed.add_sheet(self.p.make_sheet("Two"))
        self.s1, self.s2 = self.p.sheets
        with self.p.edit("w") as ed:
            self.wa = ed.add(self.s1, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
            ed.add(self.s2, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
        self.src = self.place(self.s1, SRC, (6.0, 5.0))
        self.win.pick_connector = lambda cands: next((s, c) for s, c in cands
                                                     if c.id == self.src.id)
        self.dst = self.place(self.s2, DST, (2.0, 5.0), C.PAIR_LIST)
        self.win.props_dock.hide()

    def tearDown(self):
        self.win.__dict__.pop("pick_connector", None)
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, sheet, name, at, *answers):
        before = set(sheet.entities)
        self.v.show_sheet(sheet.id)
        self.v.run(C.InsertCmd, self.lib.get("symbol", name), {})
        type_in(self.v, "%g,%g" % at, *answers)
        return [e for i, e in sheet.entities.items() if i not in before and
                isinstance(e, M.Insert)][0]

    def num(self):
        return self.s1.entities[self.wa.id].num

    def linked(self):
        """The two arrows as set up: the source named by its wire's number, the destination
        linked to it by hand and named the same."""
        src, dst = self.s1.entities[self.src.id], self.s2.entities[self.dst.id]
        self.assertTrue(self.num())
        self.assertEqual(src.attrs["TAG"], self.num())
        self.assertEqual(dst.attrs.get("FROM"), wirenums.link_to(self.s1, src))
        self.assertEqual(dst.attrs["TAG"], self.num())
        return src, dst

    # ---- the Properties panel ------------------------------------------------------------
    def panel_tag(self, sheet, ent, value):
        self.v.show_sheet(sheet.id)
        if self.win.props_dock.isHidden():
            self.win.properties()
        self.v.set_selection({ent.id})
        self.win._props_wait.stop()
        self.win.props_fill()
        w = self.win.props_panel.widgets["TAG"]
        w.setText(value)
        w.setModified(True)
        w.editingFinished.emit()

    def test_panel_destination_takes_the_name_typed(self):
        _src, dst = self.linked()
        n = len(self.p.undo_stack)
        self.panel_tag(self.s2, dst, "CR942")
        got = self.s2.entities[dst.id]
        self.assertEqual(got.attrs["TAG"], "CR942")
        self.assertNotIn("FROM", got.attrs)                 # (no longer linked: paired by name)
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertEqual(self.win.props_panel.widgets["TAG"].text(), "CR942")
        self.p.undo()
        self.linked()

    def test_panel_destination_given_another_sources_name_pairs_with_it(self):
        _src, dst = self.linked()
        with self.p.edit("w") as ed:
            ed.add(self.s1, M.Wire([(2.0, 3.0), (6.0, 3.0)]))
        other = self.place(self.s1, SRC, (6.0, 3.0))
        name = self.s1.entities[other.id].attrs["TAG"]
        self.panel_tag(self.s2, dst, name)
        got = self.s2.entities[dst.id]
        self.assertEqual(got.attrs["TAG"], name)
        self.assertNotIn("FROM", got.attrs)

    def renumbered(self, num):
        """The wire carries num, locked, and the source and its destination show it."""
        self.assertEqual(self.num(), num)
        self.assertTrue(self.s1.entities[self.wa.id].num_lock)
        self.assertEqual(self.s1.entities[self.src.id].attrs["TAG"], num)
        dst = self.s2.entities[self.dst.id]
        self.assertEqual(dst.attrs["TAG"], num)
        self.assertEqual(dst.attrs.get("FROM"), wirenums.link_to(self.s1, self.s1.entities[
            self.src.id]))
        dw = next(w for w in self.s2.wires())
        self.assertEqual(dw.num, num)                       # (the destination's wire follows)

    def test_panel_source_on_a_numbered_wire_renumbers_the_wire(self):
        # (the owner, Nov 27 2026: "Renumber the wire"; it was put back, or refused)
        src, dst = self.linked()
        n = len(self.p.undo_stack)
        self.panel_tag(self.s1, src, "CR942")
        self.renumbered("CR942")
        self.assertEqual(len(self.p.undo_stack), n + 1)     # (one step)
        self.assertEqual(self.win.props_panel.widgets["TAG"].text(), "CR942")
        self.p.undo()
        self.assertEqual(self.s1.entities[src.id].to_dict(), src.to_dict())
        self.assertEqual(self.s2.entities[dst.id].to_dict(), dst.to_dict())
        self.linked()
        self.p.redo()
        self.renumbered("CR942")

    def test_panel_source_given_another_wires_number_asks_as_the_wire_does(self):
        # (a number another wire has: the cross-reference question, as typed on the wire;
        # cancelled, nothing changes; "just the same number", the wire takes it, locked)
        src, dst = self.linked()
        with self.p.edit("w") as ed:
            other = ed.add(self.s1, M.Wire([(2.0, 1.0), (6.0, 1.0)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[other.id], "1077")
        asked = []
        self.win.ask_cross_reference = lambda num, where: asked.append(num)
        try:
            src, dst = self.linked()
            n = len(self.p.undo_stack)
            self.panel_tag(self.s1, src, "1077")
            self.assertEqual(asked, ["1077"])
            self.assertEqual(self.s1.entities[src.id].to_dict(), src.to_dict())
            self.assertEqual(self.s2.entities[dst.id].to_dict(), dst.to_dict())
            self.assertEqual(len(self.p.undo_stack), n)
            self.assertEqual(self.win.props_panel.widgets["TAG"].text(), src.attrs["TAG"])
            self.win.ask_cross_reference = lambda num, where: asked.append(num) or "same"
            self.panel_tag(self.s1, src, "1077")
            self.renumbered("1077")
            self.assertEqual(len(self.p.undo_stack), n + 1)
            self.assertEqual(self.s1.entities[other.id].num, "1077")
        finally:
            self.win.__dict__.pop("ask_cross_reference", None)

    def other_pair(self, num):
        """Another wire numbered num, a source arrow on it (named num in capitals)."""
        with self.p.edit("w") as ed:
            other = ed.add(self.s1, M.Wire([(2.0, 1.0), (6.0, 1.0)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[other.id], num)
        arrow = self.place(self.s1, SRC, (6.0, 1.0))
        self.assertEqual(self.s1.entities[arrow.id].attrs["TAG"], num.upper())
        return self.s1.entities[other.id]

    def typed_beside_other_connectors(self, num, typed, how):
        """typed in the Properties panel for the source arrow, with connectors named typed on
        another wire (numbered num), the cross-reference question answered how: what was
        asked and told."""
        from PySide6.QtWidgets import QMessageBox
        self.other_pair(num)
        src, dst = self.linked()
        asked, told = [], []
        self.win.ask_cross_reference = lambda n, where: asked.append(n) or how
        real = QMessageBox.information
        QMessageBox.information = staticmethod(lambda *a, **k: told.append(a[2]))
        n = len(self.p.undo_stack)
        try:
            self.panel_tag(self.s1, src, typed)
        finally:
            QMessageBox.information = real
            self.win.__dict__.pop("ask_cross_reference", None)
        return src, dst, n, asked, told

    def test_panel_source_given_other_connectors_name_refused_said(self):
        # (the long battery, 0.30, seed 5243: a wire numbered 6010a, its arrows named 6010A;
        # a source arrow given 6010A renumbered its wire, but kept its old name, its
        # destinations with it: that name would join the two wires. Now refused, said)
        src, dst, n, asked, told = self.typed_beside_other_connectors("x1077", "X1077", None)
        self.assertEqual(asked, [])                         # (no wire has X1077 itself)
        self.assertEqual(len(told), 1)
        self.assertIn("X1077 is the name of connectors on another wire", told[0])
        self.assertEqual(self.s1.entities[src.id].to_dict(), src.to_dict())
        self.assertEqual(self.s2.entities[dst.id].to_dict(), dst.to_dict())
        self.assertEqual(self.num(), src.attrs["TAG"])
        self.assertEqual(len(self.p.undo_stack), n)

    def test_panel_source_given_other_connectors_name_just_the_same_refused(self):
        # ("just the same number" for a number whose wire has connectors of that name: the
        # source arrow can't take it, so nothing changes, and why is said)
        src, dst, n, asked, told = self.typed_beside_other_connectors("X1077", "X1077", "same")
        self.assertEqual(asked, ["X1077"])
        self.assertEqual(len(told), 1)
        self.assertEqual(self.s1.entities[src.id].to_dict(), src.to_dict())
        self.assertEqual(self.s2.entities[dst.id].to_dict(), dst.to_dict())
        self.assertEqual(len(self.p.undo_stack), n)

    def test_panel_source_clash_text_says_what_works(self):
        # (the owner, 0.31.1: the message said to answer Source or Destination where that
        # wouldn't help; now what it advises is what works, in each case)
        # the connectors on the wire numbered so (asked, "just the same number"): Source or
        # Destination makes it a cross-reference
        _s, _d, _n, asked, told = self.typed_beside_other_connectors("X1077", "X1077", "same")
        self.assertEqual(asked, ["X1077"])
        self.assertEqual(told, ["X1077 is the name of connectors on another wire (at 1-H4): "
                                "the source arrow can't take it without joining the two "
                                "wires. Type it again and answer Source or Destination to "
                                "make it a cross-reference, or type another name."])

    def test_clash_text_nothing_asked(self):
        # (no wire numbered so, the connectors' wire numbered x1077: nothing was asked, so
        # no answer to give)
        _s, _d, _n, asked, told = self.typed_beside_other_connectors("x1077", "X1077", None)
        self.assertEqual(asked, [])
        self.assertEqual(told, ["X1077 is the name of connectors on another wire (at 1-H4): "
                                "the source arrow can't take it without joining the two "
                                "wires. Type another name, or rename or erase those "
                                "connectors first."])

    def test_clash_text_connectors_on_a_third_wire(self):
        from PySide6.QtWidgets import QMessageBox
        # (another wire numbered X1077, the connectors named X1077 on a third, numbered x1077:
        # "just the same number" refused, and neither Source nor Destination would name the
        # arrow X1077 without joining that third wire)
        with self.p.edit("w") as ed:
            a = ed.add(self.s1, M.Wire([(2.0, 7.0), (6.0, 7.0)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[a.id], "X1077", True)
        src, dst, n, asked, told = self.typed_beside_other_connectors("x1077", "X1077", "same")
        self.assertEqual(asked, ["X1077"])
        third = ("X1077 is also the name of connectors on another wire (at 1-H4), not the one "
                 "numbered X1077: the source arrow can't take it without joining that wire "
                 "too, whichever answer is given. Type another name, or rename or erase those "
                 "connectors first.")
        self.assertEqual(told, [third])
        self.assertEqual(self.s1.entities[src.id].to_dict(), src.to_dict())
        self.assertEqual(len(self.p.undo_stack), n)
        # answered Source or Destination: refused too, as the message says, nothing changed
        # (up to 0.31.1 the wires were joined and the wire renumbered X1077, its source arrow
        # left with its old name)
        for how in ("source", "destination"):
            asked, told = [], []
            self.win.ask_cross_reference = lambda num, where: asked.append(num) or how
            real = QMessageBox.information
            QMessageBox.information = staticmethod(lambda *a, **k: told.append(a[2]))
            try:
                self.panel_tag(self.s1, src, "X1077")
            finally:
                QMessageBox.information = real
                self.win.__dict__.pop("ask_cross_reference", None)
            self.assertEqual((asked, told), (["X1077"], [third]), how)
            self.assertEqual(self.s1.entities[src.id].to_dict(), src.to_dict())
            self.assertEqual(self.s2.entities[dst.id].to_dict(), dst.to_dict())
            self.assertEqual(self.num(), src.attrs["TAG"])
            self.assertEqual(self.s1.entities[a.id].num, "X1077")
            self.assertEqual(len(self.p.undo_stack), n)

    def test_panel_source_given_other_connectors_name_as_a_cross_reference(self):
        # (answered Source: the two wires joined by a pair of connectors, the name taken)
        _src, _dst, n, asked, told = self.typed_beside_other_connectors("X1077", "X1077",
                                                                        "source")
        self.assertEqual((asked, told), (["X1077"], []))
        self.renumbered("X1077")
        self.assertEqual(len(self.p.undo_stack), n + 1)

    def test_panel_source_cross_reference_with_connectors_of_the_name_on_a_third_wire(self):
        # (the long battery, 0.31, seed 5482, step 2049: a source arrow given 4064, another
        # wire's number, answered Source; but a pair named 4064 sat on a third wire: the wires
        # were joined and the wire renumbered 4064, while its arrows kept their old name, which
        # numbering couldn't change without joining that third wire too. Now refused, said,
        # nothing changed)
        from PySide6.QtWidgets import QMessageBox
        with self.p.edit("w") as ed:
            other = ed.add(self.s1, M.Wire([(2.0, 1.0), (6.0, 1.0)]))
            third = ed.add(self.s2, M.Wire([(2.0, 2.0), (6.0, 2.0)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[other.id], "1077")
        with self.p.edit("a pair of that name elsewhere") as ed:
            ed.add(self.s2, M.Insert(DST, (2.0, 2.0), 0.0, 1.0, False, {"TAG": "1077"},
                                     self.lib.get("symbol", DST), 0.1))
        self.assertNotEqual(self.s2.entities[third.id].num, "1077")
        src, dst = self.linked()
        for how in ("source", "destination"):
            asked, told = [], []
            self.win.ask_cross_reference = lambda n, where: asked.append(n) or how
            real = QMessageBox.information
            QMessageBox.information = staticmethod(lambda *a, **k: told.append(a[2]))
            n = len(self.p.undo_stack)
            try:
                self.panel_tag(self.s1, src, "1077")
            finally:
                QMessageBox.information = real
                self.win.__dict__.pop("ask_cross_reference", None)
            self.assertEqual(asked, ["1077"])
            self.assertEqual(len(told), 1)
            self.assertIn("not the one numbered 1077", told[0])
            self.assertEqual(self.s1.entities[src.id].to_dict(), src.to_dict())
            self.assertEqual(self.s2.entities[dst.id].to_dict(), dst.to_dict())
            self.assertEqual(self.num(), src.attrs["TAG"])
            self.assertEqual(self.s1.entities[other.id].num, "1077")
            self.assertEqual(len(self.p.undo_stack), n)

    def test_panel_several_with_a_source_says_why_whatever_comes_first(self):
        # (the reason given before anything is tried, not another arrow's when it came
        # first: a destination on a wire with a typed number, whose name numbering puts back,
        # picked before a source on a numbered wire; the long battery, seed 202611270, step
        # 669)
        with self.p.edit("w") as ed:
            typed = ed.add(self.s1, M.Wire([(2.0, 8.0), (8.0, 8.0)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[typed.id], "101-1")
        with self.p.edit("destination") as ed:
            dest = ed.add(self.s1, M.Insert(DST, (8.0, 8.0), 0.0, 1.0, False,
                                              {"TAG": "122"}, self.lib.get("symbol", DST), 0.1))
        with self.p.edit("w") as ed:
            ed.add(self.s1, M.Wire([(2.0, 3.0), (6.0, 3.0)]))
        other = self.place(self.s1, SRC, (6.0, 3.0))
        self.assertLess(dest.id, other.id)
        before = {i: self.s1.entities[i].to_dict() for i in (dest.id, other.id)}
        n = len(self.p.undo_stack)
        self.v.show_sheet(self.s1.id)
        if self.win.props_dock.isHidden():
            self.win.properties()
        self.v.set_selection({dest.id, other.id})
        self.win._props_wait.stop()
        self.win.props_fill()
        w = self.win.props_panel.widgets["TAG"]
        w.setText("401")
        w.setModified(True)
        # (the destination's name put back by numbering, as on the battery's drawing: its
        # reason came first when it was tried first)
        real = wirenums.name_refused
        wirenums.name_refused = lambda *a: "numbering names it 101-1"
        try:
            w.editingFinished.emit()
        finally:
            wirenums.name_refused = real
        self.assertIn("select it alone", self.win.statusBar().currentMessage())
        self.assertEqual({i: self.s1.entities[i].to_dict() for i in before}, before)
        self.assertEqual(len(self.p.undo_stack), n)

    def test_panel_several_selected_with_a_source_says_why(self):
        # (its name is its wire's number: one at a time, as a wire's number is typed)
        src, dst = self.linked()
        with self.p.edit("w") as ed:
            ed.add(self.s1, M.Wire([(2.0, 3.0), (6.0, 3.0)]))
        other = self.place(self.s1, SRC, (6.0, 3.0))
        other = self.s1.entities[other.id]
        num, n = self.num(), len(self.p.undo_stack)
        self.v.show_sheet(self.s1.id)
        if self.win.props_dock.isHidden():
            self.win.properties()
        self.v.set_selection({src.id, other.id})
        self.win._props_wait.stop()
        self.win.props_fill()
        w = self.win.props_panel.widgets["TAG"]
        w.setText("CR942")
        w.setModified(True)
        w.editingFinished.emit()
        self.assertEqual(self.num(), num)
        self.assertEqual(self.s1.entities[other.id].to_dict(), other.to_dict())
        self.assertEqual(len(self.p.undo_stack), n)
        self.assertIn("select it alone", self.win.statusBar().currentMessage())

    def test_source_on_no_wire_takes_the_name(self):
        # (no wire to number: its name, one step; not the question a wire's number asks)
        self.linked()
        lone = self.s1.entities[self.place(self.s1, SRC, (9.0, 9.0), "ZZ").id]
        n = len(self.p.undo_stack)
        self.win.ask_cross_reference = lambda num, where: self.fail("asked")
        try:
            self.panel_tag(self.s1, lone, "CR942")
        finally:
            self.win.__dict__.pop("ask_cross_reference", None)
        self.assertEqual(self.s1.entities[lone.id].attrs["TAG"], "CR942")
        self.assertEqual(len(self.p.undo_stack), n + 1)

    # ---- its attributes window -----------------------------------------------------------
    def window_tag(self, sheet, ent, value):
        """Its attributes window answered with the tag typed (nothing else changed)."""
        from PySide6.QtWidgets import QLineEdit

        def answer(dlg):
            box = next(e for e in dlg.findChildren(QLineEdit)
                       if e.text() == ent.attrs.get("TAG"))
            box.setText(value)
            return QDialog.Accepted
        old = QDialog.exec
        QDialog.exec = answer
        try:
            self.v.show_sheet(sheet.id)
            self.win.edit_attributes(sheet.entities[ent.id])
        finally:
            QDialog.exec = old

    def test_window_destination_takes_the_name_typed(self):
        _src, dst = self.linked()
        self.window_tag(self.s2, dst, "CR942")
        got = self.s2.entities[dst.id]
        self.assertEqual(got.attrs["TAG"], "CR942")
        self.assertNotIn("FROM", got.attrs)

    def test_window_destination_given_another_source_by_comes_from_follows_it(self):
        # (a source chosen in Comes from: the link it makes wins over a name typed with it)
        src, dst = self.linked()
        with self.p.edit("w") as ed:
            ed.add(self.s1, M.Wire([(2.0, 3.0), (6.0, 3.0)]))
        other = self.place(self.s1, SRC, (6.0, 3.0))
        from PySide6.QtWidgets import QLineEdit

        def answer(dlg):
            came = dlg.findChild(QComboBox, "comes_from")
            came.setCurrentIndex(came.findData(wirenums.link_to(self.s1, other)))
            next(e for e in dlg.findChildren(QLineEdit)
                 if e.text() == dst.attrs["TAG"]).setText("CR942")
            return QDialog.Accepted
        old = QDialog.exec
        QDialog.exec = answer
        try:
            self.v.show_sheet(self.s2.id)
            self.win.edit_attributes(self.s2.entities[dst.id])
        finally:
            QDialog.exec = old
        got = self.s2.entities[dst.id]
        self.assertEqual(got.attrs.get("FROM"), wirenums.link_to(self.s1, other))
        self.assertEqual(got.attrs["TAG"], self.s1.entities[other.id].attrs["TAG"])

    def test_window_source_on_a_numbered_wire_renumbers_the_wire(self):
        src, dst = self.linked()
        n = len(self.p.undo_stack)
        self.window_tag(self.s1, src, "CR942")
        self.renumbered("CR942")
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.p.undo()
        self.linked()

    def test_window_source_renumbers_with_its_other_changes_in_one_step(self):
        # (its manufacturer typed with it: both in one step, one Undo takes both back)
        src, _dst = self.linked()
        num, n = self.num(), len(self.p.undo_stack)
        from PySide6.QtWidgets import QLabel, QLineEdit

        def answer(dlg):
            edits = dlg.findChildren(QLineEdit)
            next(e for e in edits if e.text() == num).setText("CR942")
            got = [lb.buddy() for lb in dlg.findChildren(QLabel)
                   if lb.text().startswith("Manufacturer") and lb.buddy() in edits]
            self.assertTrue(got, [lb.text() for lb in dlg.findChildren(QLabel)])
            got[0].setText("ACME")
            return QDialog.Accepted
        old = QDialog.exec
        QDialog.exec = answer
        try:
            self.v.show_sheet(self.s1.id)
            self.win.edit_attributes(self.s1.entities[src.id])
        finally:
            QDialog.exec = old
        self.renumbered("CR942")
        self.assertEqual(self.s1.entities[src.id].attrs.get("MFR"), "ACME")
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.p.undo()
        self.assertEqual(self.s1.entities[src.id].to_dict(), src.to_dict())
        self.assertEqual(self.num(), num)

    def test_window_source_given_another_wires_number_cancelled_keeps_the_rest(self):
        # (the cross-reference question cancelled, as on the wire: the name stays, the rest
        # of the answer is taken)
        src, _dst = self.linked()
        num = self.num()
        with self.p.edit("w") as ed:
            other = ed.add(self.s1, M.Wire([(2.0, 1.0), (6.0, 1.0)]))
        with self.p.edit("n") as ed:
            wirenums.set_number(ed, self.p, self.s1, self.s1.entities[other.id], "1077")
        from PySide6.QtWidgets import QLabel, QLineEdit
        asked = []
        self.win.ask_cross_reference = lambda n, where: asked.append(n)

        def answer(dlg):
            edits = dlg.findChildren(QLineEdit)
            next(e for e in edits if e.text() == num).setText("1077")
            next(lb.buddy() for lb in dlg.findChildren(QLabel)
                 if lb.text().startswith("Manufacturer")).setText("ACME")
            return QDialog.Accepted
        old = QDialog.exec
        QDialog.exec = answer
        try:
            self.v.show_sheet(self.s1.id)
            self.win.edit_attributes(self.s1.entities[src.id])
        finally:
            QDialog.exec = old
            self.win.__dict__.pop("ask_cross_reference", None)
        self.assertEqual(asked, ["1077"])
        got = self.s1.entities[src.id]
        self.assertEqual((got.attrs["TAG"], got.attrs.get("MFR")), (num, "ACME"))
        self.assertEqual(self.num(), num)

    def test_no_wire_numbers_a_source_takes_the_name(self):
        with self.p.edit("off") as ed:
            ed.project_settings({"wire_numbers": False})
        src = self.s1.entities[self.src.id]
        self.panel_tag(self.s1, src, "CR942")
        self.assertEqual(self.s1.entities[src.id].attrs["TAG"], "CR942")


if __name__ == "__main__":
    unittest.main()
