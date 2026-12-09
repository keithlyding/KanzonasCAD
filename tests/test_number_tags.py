"""Number texts or attributes: devices' tags numbered in order (the owner, Dec 9 2026: "a lot
of footprint naming conventions and tag naming conventions go in sequential order. So I'd like
to be able to automatically number those devices in order as well"): each device renamed as
typing its tag in Properties renames it, locked, its contacts and footprints following it;
footprints selected stand for their devices, in the footprints' order on the panel."""
import unittest
from unittest import mock

from PySide6.QtWidgets import QComboBox, QDialog

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import dialogs
from kanzonascad import model as M
from kanzonascad import tags


class NumberTags(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.lib = self.win.library
        self.s1 = self.p.sheets[0]
        with self.p.edit("panel") as ed:
            self.panel = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
        # three coils down the schematic, their footprints right to left on the panel (so the
        # panel's order is not the schematic's)
        self.coils = [self.place(self.s1, "symbol", "Relay coil", (3, 15 - 4 * i))
                      for i in range(3)]
        self.contact = self.place(self.s1, "symbol", "Contact NO", (12, 15),
                                  self.coils[0].attrs["TAG"])
        fp = sorted(self.lib.blocks("footprint")[0])[0]
        self.fps = [self.place(self.panel, "footprint", fp, (20 - 6 * i, 10),
                               self.coils[i].attrs["TAG"]) for i in range(3)]
        self.v.show_sheet(self.panel.id)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, sheet, kind, name, at, *more):
        self.v.show_sheet(sheet.id)
        before = set(sheet.entities)
        self.v.run(C.InsertCmd, self.lib.get(kind, name), {})
        type_in(self.v, "%g,%g" % at, *more)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in sheet.entities.items()
                if i not in before and isinstance(e, M.Insert)][0]

    def number(self, ents, prefix="VFD", start="1", mode="replace", order="across"):
        how = {"attr": "TAG", "sequence": "number", "start": start, "step": 1, "digits": 0,
               "prefix": prefix, "suffix": "", "letter_start": "A", "order": order,
               "mode": mode}
        seen = {}

        def ask(n, attrs=None):
            seen["attrs"] = attrs
            return dict(how)
        self.win.ask_numbering = ask
        said = []
        real = self.win.cmdline.add_history
        self.win.cmdline.add_history = lambda m, *a, **k: said.append(m) or real(m, *a, **k)
        try:
            self.v.set_selection({e.id for e in ents})
            self.v.run(C.NumberCmd)
        finally:
            del self.win.ask_numbering
            self.win.cmdline.add_history = real
        return seen, said

    def tag(self, sheet, e):
        return sheet.entities[e.id].attrs.get("TAG")

    def test_footprints_number_their_devices_in_panel_order(self):
        steps = len(self.p.undo_stack)
        was = [self.tag(self.s1, c) for c in self.coils]
        seen, _said = self.number(self.fps)
        self.assertEqual(seen["attrs"], {"TAG": 3})
        # (left to right on the panel: the third coil's footprint is leftmost)
        self.assertEqual([self.tag(self.s1, c) for c in self.coils], ["VFD3", "VFD2", "VFD1"])
        for c in self.coils:
            self.assertTrue(tags.locked(self.s1.entities[c.id]))
        # its footprints and contact follow it
        self.assertEqual([self.tag(self.panel, f) for f in self.fps], ["VFD3", "VFD2", "VFD1"])
        self.assertEqual(self.tag(self.s1, self.contact), "VFD3")
        self.assertEqual(len(self.p.undo_stack), steps + 1)
        self.p.undo()
        self.assertEqual([self.tag(self.s1, c) for c in self.coils], was)
        self.assertEqual([self.tag(self.panel, f) for f in self.fps], was)

    def test_devices_on_the_schematic(self):
        self.v.show_sheet(self.s1.id)
        self.number(self.coils, prefix="CR", start="10", order="down")
        self.assertEqual([self.tag(self.s1, c) for c in self.coils], ["CR10", "CR11", "CR12"])
        self.assertEqual(self.tag(self.s1, self.contact), "CR10")

    def retag(self, coil, tag):
        with self.p.edit("tag") as ed:
            cur = self.s1.entities[coil.id]
            ed.change(self.s1, cur.copy(attrs=dict(cur.attrs, TAG=tag, TAG_LOCK="1")))

    def test_swapping_tags_among_them(self):
        # (X1 and X3 already the first and third coils': numbered the other way round, each
        # takes a tag another of them has until the step ends)
        self.retag(self.coils[0], "X1")
        self.retag(self.coils[2], "X3")
        _seen, said = self.number(self.fps, prefix="X")
        self.assertEqual([self.tag(self.s1, c) for c in self.coils], ["X3", "X2", "X1"], said)
        self.assertEqual([self.tag(self.panel, f) for f in self.fps], ["X3", "X2", "X1"])

    def test_another_devices_tag_refused(self):
        self.retag(self.coils[2], "VFD2")
        was = [self.tag(self.s1, c) for c in self.coils]
        steps = len(self.p.undo_stack)
        _seen, said = self.number(self.fps[:2], prefix="VFD", start="1")
        self.assertTrue(any("Tags not numbered: VFD2 is already a device's tag" in m
                            for m in said), said)
        self.assertEqual(len(self.p.undo_stack), steps)
        self.assertEqual([self.tag(self.s1, c) for c in self.coils], was)

    def test_two_given_the_same_tag_refused(self):
        steps = len(self.p.undo_stack)
        how = {"attr": "TAG", "sequence": "number", "start": "1", "step": 0, "digits": 0,
               "prefix": "M", "suffix": "", "letter_start": "A", "order": "across",
               "mode": "replace"}
        self.win.ask_numbering = lambda n, attrs=None: dict(how)
        try:
            self.v.set_selection({f.id for f in self.fps})
            self.v.run(C.NumberCmd)
        finally:
            del self.win.ask_numbering
        self.assertEqual(len(self.p.undo_stack), steps)
        self.assertFalse(any(self.tag(self.s1, c) == "M1" for c in self.coils))

    def test_a_footprint_of_no_device(self):
        with self.p.edit("spare") as ed:
            free = ed.add(self.panel, self.fps[0].copy(pos=(40.0, 10.0), attrs={
                k: x for k, x in self.fps[0].attrs.items() if k != "PARENT"}))
            free = free.copy(attrs=dict(free.attrs, TAG="SPARE7"))
            ed.change(self.panel, free)
        self.assertIsNone(tags.parent_of(self.p, self.panel.entities[free.id]))
        self.number([free], prefix="SP", start="1")
        self.assertEqual(self.tag(self.panel, free), "SP1")

    def test_the_window_offers_tags(self):
        seen = {}

        def answer(dlg):
            what = dlg.findChild(QComboBox, "number_what")
            seen["items"] = [what.itemText(i) for i in range(what.count())]
            what.setCurrentIndex(what.findData("TAG"))
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer):
            got = dialogs.numbering_dialog(self.win, 0, None, {"TAG": 3, "DEVNAME": 3})
        self.assertEqual(seen["items"], ["Tag of the 3 selected devices",
                                         "DEVNAME of the 3 selected blocks"])
        self.assertEqual(got["attr"], "TAG")


if __name__ == "__main__":
    unittest.main()
