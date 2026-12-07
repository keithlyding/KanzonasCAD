"""The layer a sheet's new wires go on until one is picked there (the owner, Dec 3 2026: "when
a project is reopened, the wire layer for schematics defaults to the main wire layer set in
the properties? Instead, can it default to the predominant wire layer on that respective
page?... User can either select predominant wire, default wire, or if the user changes the
wire layer, it will stay that layer on any sheet"; predominant by count: "the most commonly
used"). Project properties, Wire layers: A sheet starts on."""
import unittest

from PySide6.QtWidgets import QComboBox

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import dialogs
from kanzonascad import model as M
from kanzonascad import wirelayers


class WireLayerStartTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        with self.p.edit("layers") as ed:
            wirelayers.add_preset(ed, self.p, ["24 VDC", "120 V"])
        self.s1 = self.v.sheet()
        self.win.add_sheet()
        self.s2 = self.v.sheet()
        # sheet 1: three short 24 V wires and two long 120 V ones (most by count: 24 V)
        with self.p.edit("wires") as ed:
            for i in range(3):
                ed.add(self.s1, M.Wire([(1, 1 + i), (1.5, 1 + i)], layer="24VDC BLU"))
            for i in range(2):
                ed.add(self.s1, M.Wire([(1, 6 + i), (15, 6 + i)], layer="120V BLK"))
        self.v.show_sheet(self.s1.id)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def mode(self, m):
        with self.p.edit("start") as ed:
            ed.project_settings({"wire_layer_start": m})

    def test_most_used_to_start_and_default_picked(self):
        # (most used, to start since 0.34.7: the owner, Dec 7 2026)
        self.assertEqual(wirelayers.start_mode(self.p), "most")
        self.assertEqual(C.wire_layer(self.v), "24VDC BLU")
        self.mode("default")
        self.assertEqual(C.wire_layer(self.v), "WIRES")

    def test_most_used_by_count_and_a_pick_stays(self):
        self.mode("most")
        self.assertEqual(C.wire_layer(self.v), "24VDC BLU")
        self.v.show_sheet(self.s2.id)                       # (no wires: its default)
        self.assertEqual(C.wire_layer(self.v), "WIRES")
        self.v.show_sheet(self.s1.id)
        # (a pick on the sheet stays there, even the project's default)
        self.assertTrue(C.set_wire_layer(self.v, "WIRES"))
        self.assertEqual(C.wire_layer(self.v), "WIRES")
        self.v.show_sheet(self.s2.id)
        self.v.show_sheet(self.s1.id)
        self.assertEqual(C.wire_layer(self.v), "WIRES")
        # (layer 0 goes back to the most used)
        C.set_wire_layer(self.v, "0")
        self.assertEqual(C.wire_layer(self.v), "24VDC BLU")
        # (it follows the drawing: three more 120 V wires)
        with self.p.edit("more") as ed:
            for i in range(3):
                ed.add(self.s1, M.Wire([(3, 1 + i), (4, 1 + i)], layer="120V BLK"))
        self.assertEqual(C.wire_layer(self.v), "120V BLK")

    def test_stay_on_every_sheet(self):
        self.mode("stay")
        self.assertEqual(C.wire_layer(self.v), "WIRES")
        C.set_wire_layer(self.v, "120V RED")
        self.v.show_sheet(self.s2.id)
        self.assertEqual(C.wire_layer(self.v), "120V RED")
        C.set_wire_layer(self.v, "24VDC BLU")
        self.v.show_sheet(self.s1.id)
        self.assertEqual(C.wire_layer(self.v), "24VDC BLU")
        self.assertEqual(self.win.sch_layer_box.currentText(), "24VDC BLU")

    def test_set_in_project_properties_and_saved(self):
        def answer(dlg):
            box = dlg.findChild(QComboBox, "wire_layer_start")
            box.setCurrentIndex(box.findData("default"))
            return dialogs.QDialog.Accepted
        real = dialogs.QDialog.exec
        dialogs.QDialog.exec = answer
        try:
            self.win.project_properties(3)
        finally:
            dialogs.QDialog.exec = real
        self.assertEqual(self.p.settings["wire_layer_start"], "default")
        self.assertEqual(self.win.sch_layer_box.currentText(), "WIRES")
        # (picked: kept when saved and opened again, not switched to the most used)
        q = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(wirelayers.start_mode(q), "default")
        self.v.undo()
        self.assertEqual(wirelayers.start_mode(self.p), "most")


if __name__ == "__main__":
    unittest.main()
