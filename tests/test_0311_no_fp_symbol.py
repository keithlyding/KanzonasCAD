"""No footprint needed on a symbol in the library (the owner, 0.31.1): Block properties' tick
box; every device placed from it starts out ticked (BlockDef.no_fp), a device can be unticked
on its own (NO_FP "0"), and the built-in motors and local disconnects ship ticked."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QCheckBox, QDialog, QMessageBox

from tests.test_025_missing_footprints import Base

from kanzonascad import library_panel
from kanzonascad import missing_fp as MF
from kanzonascad import model as M

NAME = "Battery 0311 light"


class SymbolTickTest(Base):
    def setUp(self):
        super().setUp()
        self.lib = self.win.library
        mine = M.BlockDef.from_dict(dict(self.light.to_dict(), name=NAME))
        self.lib.save_block(mine)
        with self.p.edit("block") as ed:
            ed.block(self.lib.get("symbol", NAME))

    def tearDown(self):
        self.lib.delete_block("symbol", NAME)
        super().tearDown()

    def mine(self, at, tag):
        return self.add(self.p.blocks[NAME], at, TAG=tag, DEV=tag.lower())

    def tick_in_library(self, on, update=True):
        seen = {}

        def answer(dlg):
            b = dlg.findChild(QCheckBox, "block_no_footprint")
            seen["was"] = b.isChecked()
            b.setChecked(on)
            return QDialog.Accepted
        with mock.patch.object(library_panel.QDialog, "exec", answer), \
                mock.patch.object(QMessageBox, "question",
                                  return_value=QMessageBox.Yes if update else QMessageBox.No):
            new = self.win.block_properties("symbol", NAME)
        return new, seen["was"]

    def test_devices_follow_their_symbol(self):
        a = self.mine((2, 8), "LT1")
        self.assertEqual(self.missing(), ["LT1"])
        new, was = self.tick_in_library(True)
        self.assertFalse(was)
        self.assertTrue(new.no_fp)
        self.assertTrue(self.lib.get("symbol", NAME).no_fp)
        # the drawing's copy updated (Yes): its device ticked, nothing written on it
        self.assertTrue(MF.not_needed(self.s.entities[a.id]))
        self.assertNotIn("NO_FP", self.s.entities[a.id].attrs)
        self.assertEqual(self.missing(), [])
        # a device placed now starts out ticked
        self.mine((4, 8), "LT2")
        self.assertEqual(self.missing(), [])
        self.p.undo()
        self.p.undo()
        self.assertEqual(self.missing(), ["LT1"])
        # shown ticked when opened again
        self.assertTrue(self.tick_in_library(True, update=False)[1])

    def test_not_updated_the_drawing_stays(self):
        self.mine((2, 8), "LT1")
        self.tick_in_library(True, update=False)
        self.assertEqual(self.missing(), ["LT1"])

    def test_a_device_unticked_on_its_own(self):
        a = self.mine((2, 8), "LT1")
        b = self.mine((4, 8), "LT2")
        self.tick_in_library(True)

        def tick(on):
            def answer(dlg):
                dlg.findChild(QCheckBox, "no_footprint").setChecked(on)
                return QDialog.Accepted
            return answer
        seen = {}

        def look(dlg):
            seen["box"] = dlg.findChild(QCheckBox, "no_footprint").isChecked()
            return QDialog.Accepted
        with mock.patch.object(library_panel.QDialog, "exec", look):
            self.win.edit_attributes(self.s.entities[a.id])
        self.assertTrue(seen["box"])
        self.assertNotIn("NO_FP", self.s.entities[a.id].attrs)   # (OK: nothing of its own)
        with mock.patch.object(library_panel.QDialog, "exec", tick(False)):
            self.win.edit_attributes(self.s.entities[a.id])
        self.assertEqual(self.s.entities[a.id].attrs.get("NO_FP"), "0")
        self.assertEqual(self.missing(), ["LT1"])
        # (its symbol unticked and ticked again: still its own)
        self.tick_in_library(False)
        self.tick_in_library(True)
        self.assertEqual(self.missing(), ["LT1"])
        # ticked again: as its symbol says, nothing of its own
        with mock.patch.object(library_panel.QDialog, "exec", tick(True)):
            self.win.edit_attributes(self.s.entities[a.id])
        self.assertNotIn("NO_FP", self.s.entities[a.id].attrs)
        self.assertEqual(self.missing(), [])
        self.assertNotIn("NO_FP", self.s.entities[b.id].attrs)

    def test_the_properties_panel(self):
        a = self.mine((2, 8), "LT1")
        self.tick_in_library(True)
        self.win.properties()
        self.v.set_selection({a.id})
        self.win._props_wait.stop()
        self.win.props_fill()
        w = self.win.props_panel.body.findChild(QCheckBox, "prop_nofp")
        self.assertTrue(w.isChecked())
        w.click()
        self.assertEqual(self.s.entities[a.id].attrs.get("NO_FP"), "0")
        self.assertEqual(self.missing(), ["LT1"])

    def test_saved_with_the_block(self):
        self.mine((2, 8), "LT1")
        self.tick_in_library(True)
        path = os.path.join(tempfile.mkdtemp(), "f.kzcad")
        self.p.save(path, backups=0)
        q = M.Project.load(path)
        self.assertTrue(q.blocks[NAME].no_fp)
        self.assertEqual(MF.find(q).missing, [])

    def test_with_flag(self):
        self.assertEqual(MF.with_flag({}, True), {"NO_FP": "1"})
        self.assertEqual(MF.with_flag({"NO_FP": "1"}, False), {})
        self.assertEqual(MF.with_flag({}, True, True), {})
        self.assertEqual(MF.with_flag({}, False, True), {"NO_FP": "0"})
        self.assertEqual(MF.with_flag({"NO_FP": "0"}, True, True), {})

    def test_a_footprint_never_carries_it(self):
        from kanzonascad.library_panel import block_with_details
        d = M.BlockDef.from_dict(dict(self.light.to_dict(), no_fp=True))
        new, _m = block_with_details(d, {"kind": "footprint"})
        self.assertFalse(new.no_fp)


class BuiltinTest(unittest.TestCase):
    def test_motors_and_local_disconnects_ship_ticked(self):
        from kanzonascad.symbols_iec import iec_symbols
        from kanzonascad.symbols_jic import builtin_symbols
        ticked = sorted(d.name for d in builtin_symbols() + iec_symbols() if d.no_fp)
        self.assertEqual(ticked, sorted([
            "Motor", "Motor 3-phase", "Local disconnect 3-pole",
            "Motor (IEC)", "Motor 3-phase (IEC)", "Local disconnector 3-pole (IEC)"]))
        for d in builtin_symbols() + iec_symbols():
            if d.no_fp:
                self.assertEqual((d.kind, d.role), ("symbol", "device"), d.name)


if __name__ == "__main__":
    unittest.main()
