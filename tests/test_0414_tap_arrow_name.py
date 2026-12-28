"""A destination arrow on a tap of a wire whose number was typed (locked), given another source
arrow's name in the Properties panel: paired with that source, its wire would be a tap of the
typed number's wire and the source's wire with it, so numbering names the arrow that tap's
number (203a's tap: 203AA). The name is refused, said with that name, and nothing changes (the
nightly battery, Dec 24 2026, seed 202612241, step 2440: destination 203A on a tap of 203a,
916 typed, refused as 203AA)."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad.wirenums import ARROWS

SRC, DST = ARROWS


class TapArrowNameTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.lib = self.win.library
        with self.p.edit("sheets") as ed:
            ed.add_sheet(self.p.make_sheet("Two"))
            ed.project_settings({"tap_style": "a"})     # (taps 203aa, 203ab...: as there)
        self.s1, self.s2 = self.p.sheets
        with self.p.edit("w") as ed:
            ed.add(self.s1, M.Wire([(2.0, 3.0), (6.0, 3.0)]))
            # (on the second sheet a wire numbered by hand, 203a, and a tap off it)
            self.feed = ed.add(self.s2, M.Wire([(8.0, 6.0), (8.0, 2.0)], num="203a",
                                               num_lock=True))
            self.tap = ed.add(self.s2, M.Wire([(8.0, 4.0), (5.0, 4.0)], num="203a",
                                              num_lock=True))
        self.other = self.place(self.s1, SRC, (6.0, 3.0))
        self.dst = self.place(self.s2, DST, (5.0, 4.0), "203A")
        self.win.props_dock.hide()

    def tearDown(self):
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

    def test_name_refused_as_the_taps_number(self):
        name = self.s1.entities[self.other.id].attrs["TAG"]
        dst = self.s2.entities[self.dst.id]
        self.assertNotEqual(dst.attrs.get("TAG"), name)
        before = {s.id: {i: e.to_dict() for i, e in s.entities.items()} for s in self.p.sheets}
        n = len(self.p.undo_stack)
        self.v.show_sheet(self.s2.id)
        self.win.properties()
        self.v.set_selection({dst.id})
        self.win._props_wait.stop()
        self.win.props_fill()
        self.win.statusBar().clearMessage()
        w = self.win.props_panel.widgets["TAG"]
        w.setText(name)
        w.setModified(True)
        w.editingFinished.emit()
        self.assertEqual(self.win.statusBar().currentMessage(), "Tag: numbering names it 203AA")
        self.assertEqual(len(self.p.undo_stack), n)
        self.assertEqual({s.id: {i: e.to_dict() for i, e in s.entities.items()}
                          for s in self.p.sheets}, before)


if __name__ == "__main__":
    unittest.main()
