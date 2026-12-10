"""A dashed box's note justified, and a less crowded ribbon (the owner, Dec 10 2026):
- "I also need to be able to justify the text inside the dashed polygon and box
  right/left/middle/top/bottom like other text": DashBox.just, in its window and Properties.
- "dashed polygon and box should be available in panel as well. If you need to combine
  anything in panel, combine linear and aligned dimensions."
- "the schematic tab is getting really crowded... combine delete wire and trim wire, linear and
  aligned dimensions, and color label and wire size. For all things combined, the last used
  needs to be the one that's visible": a split button shows the command used last, however it
  was started, and keeps showing it after the program is closed and opened again.
- "a little pop out button in applicable sections. The lesser used stuff can go in there. But
  auto cad's pop out buttons are too small and they have no text": a More button, named, as
  big as its group's others; the list he agreed to, "except I use stretch quite often"; on the
  Panel tab an Annotate group, Dashed box and Dashed polygon under its More."""
import json
import unittest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import paths
from kanzonascad.ribbon import MoreButton, SplitButton

BOX = [(1.0, 5.0), (7.0, 5.0), (7.0, 1.0), (1.0, 1.0)]


def lines(box):
    return [e for e in box.parts() if isinstance(e, M.Text) and e.text != box.tag()]


class JustifyTest(unittest.TestCase):
    def box(self, just="TL", text="ONE\nTWO", cls=M.DashBox, pts=BOX):
        return cls(pts, text=text, height=0.1, just=just)

    def test_top_left_as_before(self):
        b = self.box()
        a, m = BOX[0], 0.1 * 0.6
        self.assertEqual(b.note_point(), (a[0] + m, a[1] - m))
        first = lines(b)[0]
        self.assertEqual((first.align, first.valign), ("left", "top"))
        self.assertEqual(tuple(first.pos), (a[0] + m, a[1] - m))
        self.assertNotIn("just", b.to_dict())

    def test_middle_center_and_bottom_right(self):
        b = self.box("MC")
        self.assertEqual(b.note_point(), (4.0, 3.0))
        got = lines(b)
        self.assertEqual({t.align for t in got}, {"center"})
        # (the two lines as one block, its middle on the box's)
        top = got[0].pos[1]
        bottom = got[1].pos[1] - got[1].height
        self.assertAlmostEqual((top + bottom) / 2.0, 3.0)
        b = self.box("BR")
        m = 0.1 * 0.6
        self.assertEqual(b.note_point(), (7.0 - m, 1.0 + m))
        got = lines(b)
        self.assertEqual({t.align for t in got}, {"right"})
        self.assertAlmostEqual(got[-1].pos[1] - got[-1].height, 1.0 + m)

    def test_kept_by_save_copy_move_and_a_dragged_note(self):
        b = self.box("TR")
        back = M.Entity.from_dict(json.loads(json.dumps(b.to_dict())))
        self.assertEqual(back.just, "TR")
        moved = b.moved(2.0, 1.0) if hasattr(b, "moved") else b._map(
            lambda q: (q[0] + 2.0, q[1] + 1.0))
        self.assertEqual(moved.just, "TR")
        self.assertEqual(moved.note_point(), (b.note_point()[0] + 2.0, b.note_point()[1] + 1.0))
        dragged = b.copy(note_at=[3.0, 3.0])
        self.assertEqual(dragged.note_point(), (3.0, 3.0))
        self.assertEqual(lines(dragged)[0].align, "right")
        self.assertEqual(M.DashBox(BOX, just="XX").just, "TL")

    def test_a_polygon_by_its_bounding_box(self):
        pts = [(1.0, 1.0), (5.0, 1.0), (5.0, 3.0), (3.0, 3.0), (3.0, 6.0), (1.0, 6.0)]
        p = self.box("BC", cls=M.DashPolygon, pts=pts)
        got = p.note_point()
        self.assertAlmostEqual(got[0], 3.0)
        self.assertAlmostEqual(got[1], 1.0 + 0.1 * 0.6)
        # (top left: inside its top left corner, as before)
        got = self.box(cls=M.DashPolygon, pts=pts).note_point()
        self.assertAlmostEqual(got[0], 1.0 + 0.06)
        self.assertAlmostEqual(got[1], 6.0 - 0.06)


class InTheAppTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.win.__dict__.pop("ask_dash_box", None)
        st = paths.settings()
        for k in st.allKeys():
            if k.startswith("ribbon_last"):
                st.remove(k)
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_chosen_in_its_window(self):
        def answer(dlg):
            c = dlg.findChild(QComboBox, "dash_just")
            c.setCurrentIndex(c.findData("BR"))
            return QDialog.Accepted
        from unittest import mock
        before = set(self.s.entities)
        with mock.patch("PySide6.QtWidgets.QDialog.exec", answer):
            self.v.run(C.DashBoxCmd)
            type_in(self.v, "#1,5", "#7,1")
        got = [e for i, e in self.s.entities.items() if i not in before]
        self.assertEqual([e.just for e in got], ["BR"])
        # (and changed there later: double-click)
        b = got[0]

        def middle(dlg):
            c = dlg.findChild(QComboBox, "dash_just")
            c.setCurrentIndex(c.findData("MC"))
            return QDialog.Accepted
        with mock.patch("PySide6.QtWidgets.QDialog.exec", middle):
            self.win.edit_dash_box(self.s.entities[b.id])
        self.assertEqual(self.s.entities[b.id].just, "MC")

    def test_in_properties(self):
        from PySide6.QtTest import QTest
        with self.p.edit("box") as ed:
            b = ed.add(self.s, M.DashBox(BOX, text="NOTE", height=0.1))
        self.win.properties()
        self.v.set_selection({b.id})
        for _i in range(500):
            if not self.win.props_busy():
                break
            QTest.qWait(5)
        c = self.win.props_panel.widgets["dash_just"]
        i = c.findText("Bottom center")
        c.setCurrentIndex(i)
        c.activated.emit(i)
        for _i in range(500):
            if not self.win.props_busy():
                break
            QTest.qWait(5)
        self.assertEqual(self.s.entities[b.id].just, "BC")

    def splits(self, tab):
        r = self.win.ribbon
        page = r.widget(r.tab_index(tab)).widget()
        return [b for b in page.findChildren(SplitButton)]

    def holding(self, tab, key):
        a = self.win.acts[key]
        got = [b for b in self.splits(tab) if a in b.menu().actions()]
        self.assertEqual(len(got), 1, "%s on %s" % (key, tab))
        return got[0]

    def test_the_buttons_combined(self):
        for tab, pairs in (("Schematic", (("trim_wire", "del_wire"), ("wire_size", "wire_color"),
                                          ("dim_linear", "dim_aligned"))),
                           ("Panel", (("dim_linear", "dim_aligned"),)),
                           ("Home", (("dim_linear", "dim_aligned"),))):
            for a, b in pairs:
                btn = self.holding(tab, a)
                self.assertIn(self.win.acts[b], btn.menu().actions())

    def groups(self, tab):
        r = self.win.ribbon
        page = r.widget(r.tab_index(tab))
        r.setCurrentWidget(page)
        r.fit(4000)
        return {g.box.findChildren(type(g.box.layout().itemAt(1).widget()))[-1].text(): g
                for g in r._groups[page.widget()]}

    def more_of(self, tab, group):
        got = [w for w in self.groups(tab)[group].widgets if isinstance(w, MoreButton)]
        self.assertEqual(len(got), 1, "one More on %s, %s" % (tab, group))
        return got[0]

    def test_more_buttons(self):
        a = self.win.acts
        want = {("Schematic", "Symbols"): ("explode", "tag_side", "new_part"),
                ("Schematic", "Modify"): ("mirror", "align_obj", "distribute"),
                ("Schematic", "Dimensions"): ("dim_units",),
                ("Schematic", "Edit wires"): ("del_dot", "clean_wires"),
                ("Schematic", "Numbering"): ("lock_numbers", "num_source"),
                ("Schematic", "Cross-references"): ("xref_freeze", "xref_auto"),
                ("Panel", "Modify"): ("mirror",),
                ("Panel", "Annotate"): ("dim_units", "dash_box", "dash_poly"),
                ("Panel", "Real size"): ("sheet_scale",)}
        for (tab, group), keys in want.items():
            m = self.more_of(tab, group)
            self.assertEqual(m.menu().actions(), [a[k] for k in keys], (tab, group))
            # (named, and as big as the group's other buttons: not AutoCAD's tiny arrow)
            self.assertEqual(m.text(), "More")
            self.assertNotEqual(m.toolButtonStyle(), Qt.ToolButtonIconOnly, (tab, group))
            others = [w for w in self.groups(tab)[group].widgets if w is not m]
            self.assertGreaterEqual(m.sizeHint().height(),
                                    min(w.sizeHint().height() for w in others))
            # (not shown on the group itself as well)
            shown = {w.defaultAction() for w in others if hasattr(w, "defaultAction")}
            self.assertFalse(shown & {a[k] for k in keys}, (tab, group))
        # (Stretch stays out on the button row: "I use stretch quite often")
        for tab in ("Schematic", "Panel"):
            row = {w.defaultAction() for w in self.groups(tab)["Modify"].widgets
                   if not isinstance(w, MoreButton)}
            self.assertIn(a["stretch"], row)
        # (Align and Distribute shown on the Panel tab: "pretty helpful in a panel drawing too")
        row = {w.defaultAction() for w in self.groups("Panel")["Modify"].widgets
               if not isinstance(w, MoreButton)}
        self.assertTrue({a["align_obj"], a["distribute"]} <= row)
        self.assertNotIn("Arrange", self.groups("Panel"))
        self.assertNotIn("Dimensions", self.groups("Panel"))

    def test_the_last_used_is_shown_and_remembered(self):
        trim = self.holding("Schematic", "trim_wire")
        self.assertIs(trim.defaultAction(), self.win.acts["trim_wire"])
        # (from the button's list, or the menu: the same action)
        self.win.acts["del_wire"].trigger()
        self.v.escape()
        self.assertIs(trim.defaultAction(), self.win.acts["del_wire"])
        # (typed on the command line: both tabs' Dimensions buttons follow)
        self.v.run(C.DimAlignedCmd)
        self.v.escape()
        self.assertIs(self.holding("Schematic", "dim_linear").defaultAction(),
                      self.win.acts["dim_aligned"])
        self.assertIs(self.holding("Panel", "dim_linear").defaultAction(),
                      self.win.acts["dim_aligned"])
        # (the next time the program starts)
        win2, _v2 = window()
        try:
            r = win2.ribbon
            page = r.widget(r.tab_index("Schematic")).widget()
            faces = {b.defaultAction() for b in page.findChildren(SplitButton)}
            self.assertIn(win2.acts["del_wire"], faces)
            self.assertIn(win2.acts["dim_aligned"], faces)
        finally:
            win2.tabs.widget(0).project.saved_at = len(win2.tabs.widget(0).project.undo_stack)
            win2.close()


if __name__ == "__main__":
    unittest.main()
