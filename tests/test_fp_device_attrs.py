"""Attributes added to footprints and their devices, shown on the footprint (the owner, Dec 8
2026: "I need footprint attributes to all be displayable. They can default off, but if I add
an attribute, I need to be able to make it displayable. I added IPA to the VFDs, but I can't
make it displayable": IPA added to the drive's footprint block showed only at its spot, at
the block's 0.08", 0.01" on paper on a 1:8 panel, and Shown on it didn't list it). A footprint
block's own attribute is a line its label can show; an attribute added to a device's block is
its footprint's too, as its ratings are, kept the same both ways. Listed under Shown on it,
off to start; ticked, written on the footprint at the label's size, not also at its spot."""
import unittest
from unittest import mock

from PySide6.QtWidgets import QCheckBox, QDialog, QLineEdit

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import props_panel
from kanzonascad import tags

SYM = "Test drive 0835"
FP = "Test drive 0835 footprint"


class DeviceAttrs(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        sym = M.BlockDef(SYM, "symbol", [M.Polyline([(0, 0), (1, 0), (1, 1), (0, 1)], True)],
                         tag_pos=(0.5, 1.2), prefix="VFD", role="device",
                         pins=[{"name": "1", "pos": (0, 0.5)}],
                         attr_texts=[{"attr": "HP", "pos": (0.5, -0.2), "height": 0.08},
                                     {"attr": "IPA", "pos": (0.5, -0.4), "height": 0.08},
                                     {"attr": "ADDR0", "pos": (0.5, -0.6), "height": 0.08}])
        fp = M.BlockDef(FP, "footprint", [M.Polyline([(0, 0), (3, 0), (3, 4), (0, 4)], True)],
                        tag_pos=(1.5, 2.0),
                        attr_texts=[{"attr": "OWNIPA", "pos": (0.0, -4.0), "height": 0.08}])
        with self.p.edit("blocks") as ed:
            ed.block(sym)
            ed.block(fp)
            self.panel = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
        with self.p.edit("device") as ed:
            self.dev = ed.add(self.s, M.Insert(SYM, (5, 5), defn=self.p.blocks[SYM],
                                               attrs={"TAG": "VFD201", "DEV": "d201",
                                                      "HP": "5", "IPA": "13.2",
                                                      "ADDR0": "I:1/0"}))
        attrs = tags.link_footprint({}, self.dev, self.p.blocks[FP])
        with self.p.edit("footprint") as ed:
            self.fp = ed.add(self.panel, M.Insert(FP, (10, 10), defn=self.p.blocks[FP],
                                                  attrs=attrs, label="tag"))
        self.v.show_sheet(self.panel.id)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def now(self, e, sheet=None):
        return (sheet or self.panel).entities[e.id]

    def test_the_footprint_has_it_and_shows_it_when_ticked(self):
        self.assertEqual(tags.linked_keys(self.dev)[-1], "IPA")
        self.assertNotIn("ADDR0", tags.linked_keys(self.dev))        # (its wiring: not)
        fp = self.now(self.fp)
        self.assertEqual(fp.attrs.get("IPA"), "13.2")
        self.assertEqual([k for k, _t in fp.label_texts()], ["tag"])  # (off to start)
        # (the Properties panel's footprint lines offer it)
        lines = props_panel.footprint_lines(self.win, self.p, self.panel, [fp])
        self.assertTrue(any("IPA" in f.key for f in lines), [f.key for f in lines])
        seen = {}

        def answer(dlg):
            box = dlg.findChild(QCheckBox, "label_IPA")
            seen["box"] = box is not None and not box.isChecked()
            box.setChecked(True)
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer):
            self.win.edit_attributes(fp)
        self.assertTrue(seen["box"])
        self.assertEqual([t.text for _k, t in self.now(self.fp).label_texts()],
                         ["VFD201", "13.2"])
        self.p.undo()
        self.assertEqual([k for k, _t in self.now(self.fp).label_texts()], ["tag"])

    def test_kept_the_same_both_ways(self):
        with self.p.edit("label") as ed:
            ed.change(self.panel, self.now(self.fp).copy(label="tag,IPA"))
        # changed on the device: the footprint follows
        dev = self.now(self.dev, self.s)
        with self.p.edit("device IPA") as ed:
            ed.change(self.s, dev.copy(attrs=dict(dev.attrs, IPA="16")))
        self.assertEqual(self.now(self.fp).attrs.get("IPA"), "16")
        self.assertIn("16", [t.text for _k, t in self.now(self.fp).label_texts()])

        # changed on the footprint (its window): the device has it
        def answer(dlg):
            e = dlg.findChild(QLineEdit, "linked_IPA")
            e.setText("18")
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer):
            self.win.edit_attributes(self.now(self.fp))
        self.assertEqual(self.now(self.dev, self.s).attrs.get("IPA"), "18")
        self.assertEqual(self.now(self.fp).attrs.get("IPA"), "18")


    def test_the_footprint_blocks_own_attribute(self):
        # (typed in the footprint's window: shown at its spot, as before, until ticked)
        def type_it(dlg):
            dlg.findChild(QLineEdit, "attr_OWNIPA").setText(".50")
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", type_it):
            self.win.edit_attributes(self.now(self.fp))
        fp = self.now(self.fp)
        self.assertEqual([n for n, *_x in fp.attr_spots()], ["OWNIPA"])
        lines = props_panel.footprint_lines(self.win, self.p, self.panel, [fp])
        self.assertTrue(any("OWNIPA" in f.key for f in lines), [f.key for f in lines])
        seen = {}

        def tick(dlg):
            box = dlg.findChild(QCheckBox, "label_OWNIPA")
            seen["offered"] = box is not None and not box.isChecked()
            box.setChecked(True)
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", tick):
            self.win.edit_attributes(fp)
        self.assertTrue(seen["offered"])
        fp = self.now(self.fp)
        got = dict((k, t) for k, t in fp.label_texts())
        self.assertEqual(got["OWNIPA"].text, ".50")
        # (at the label's size, paper inches times the sheet's scale, like its tag)
        self.assertAlmostEqual(got["OWNIPA"].height, got["tag"].height)
        self.assertEqual(fp.attr_spots(), [])                # (not also at its spot)


if __name__ == "__main__":
    unittest.main()
