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

from PySide6.QtWidgets import QCheckBox, QDialog, QLineEdit, QMessageBox, QPlainTextEdit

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


IPFP = "Test drive 0835 networked"


class JoinedLines(unittest.TestCase):
    """A footprint block's joined label lines (the owner, Dec 8 2026: "IPA first three octets
    as one attribute, then the address as another but mash them together to make it look like
    a full ip address ... don't store the attribute values in the block, because I can just
    select all the footprints and edit them at the same time")."""

    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        fp = M.BlockDef(IPFP, "footprint", [M.Polyline([(0, 0), (3, 0), (3, 4), (0, 4)], True)],
                        tag_pos=(1.5, 2.0),
                        attr_texts=[{"attr": "IPNET", "pos": (0.0, -4.0), "height": 0.08},
                                    {"attr": "IPHOST", "pos": (0.0, -4.2), "height": 0.08}],
                        label_joins={"ip": "{IPNET}.{iphost}"})
        with self.p.edit("blocks") as ed:
            ed.block(fp)
            self.panel = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
        with self.p.edit("footprints") as ed:
            self.a = ed.add(self.panel, M.Insert(IPFP, (10, 10), defn=self.p.blocks[IPFP],
                                                 attrs={"TAG": "VFD201"}, label="tag"))
            self.b = ed.add(self.panel, M.Insert(IPFP, (20, 10), defn=self.p.blocks[IPFP],
                                                 attrs={"TAG": "VFD202"}, label="tag"))
        self.v.show_sheet(self.panel.id)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def now(self, e):
        return self.panel.entities[e.id]

    def test_kept_with_the_block(self):
        d = self.p.blocks[IPFP]
        self.assertEqual(d.label_joins, {"IP": "{IPNET}.{iphost}"})
        self.assertEqual(M.BlockDef.from_dict(d.to_dict()).label_joins, d.label_joins)
        self.assertEqual(M.join_parts(d.label_joins["IP"]), ["IPNET", "IPHOST"])
        self.assertEqual(M.footprint_attrs(d), ["IPNET", "IPHOST", "IP"])
        # (Block properties' text: one a line; a line naming nothing, or itself, left out)
        got = M.parse_label_joins("ip = {IPNET}.{IPHOST}\nNOPE = plain\nX = {X}\n= {A}")
        self.assertEqual(got, {"IP": "{IPNET}.{IPHOST}"})
        self.assertEqual(M.parse_label_joins(M.format_label_joins(got)), got)

    def test_typed_on_all_at_once_and_shown(self):
        self.v.set_selection({self.a.id, self.b.id})
        self.win.props_fill()
        fields = props_panel.fields_for(self.win, self.p, self.panel,
                                        [self.now(self.a), self.now(self.b)])
        by_key = {f.key: f for _t, fs in fields for f, _v, _x in fs}
        self.win.props_apply(by_key["attr_IPNET"], "192.168.10")
        self.assertEqual([self.now(e).attrs.get("IPNET") for e in (self.a, self.b)],
                         ["192.168.10", "192.168.10"])
        # (not kept in the block)
        self.assertNotIn("192.168.10", str(self.p.blocks[IPFP].to_dict()))
        # offered on both, off to start; ticked on both at once
        self.assertIn("label_IP", by_key)
        self.win.props_apply(by_key["label_IP"], True)
        for e, host in ((self.a, "21"), (self.b, "")):
            if host:
                with self.p.edit("host") as ed:
                    ed.change(self.panel, self.now(e).copy(
                        attrs=dict(self.now(e).attrs, IPHOST=host)))
        lines = dict(self.now(self.a).label_texts())
        self.assertEqual(lines["IP"].text, "192.168.10.21")
        self.assertAlmostEqual(lines["IP"].height, lines["tag"].height)
        # (a part not typed yet shows ?)
        self.assertEqual(dict(self.now(self.b).label_texts())["IP"].text, "192.168.10.?")
        # (its parts not also at their spots)
        self.assertEqual(self.now(self.a).attr_spots(), [])
        # unticked: the parts at their spots again, as before
        with self.p.edit("off") as ed:
            ed.change(self.panel, self.now(self.a).copy(label="tag"))
        self.assertEqual(sorted(n for n, *_x in self.now(self.a).attr_spots()),
                         ["IPHOST", "IPNET"])

    def test_none_typed_no_line(self):
        with self.p.edit("on") as ed:
            ed.change(self.panel, self.now(self.a).copy(label="tag,IP"))
        self.assertEqual([k for k, _t in self.now(self.a).label_texts()], ["tag"])

    def test_block_properties(self):
        from kanzonascad import library_panel as LP
        d = self.p.blocks[IPFP]
        new, _pins = LP.block_with_details(d, {"kind": "footprint",
                                               "label_joins": {"ADDR_IP": "{IPNET}.{IPHOST}"}})
        self.assertEqual(new.label_joins, {"ADDR_IP": "{IPNET}.{IPHOST}"})
        # (the window: Joined lines, one a line, saved with the block, its copies updated)
        self.win.library.save_block(d)
        seen = {}

        def answer(dlg):
            box = dlg.findChild(QPlainTextEdit, "label_joins")
            seen["text"] = box.toPlainText()
            box.setPlainText("IP = {IPNET}.{IPHOST}\nNET = {IPNET}.0")
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer), \
                mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            got = self.win.block_properties("footprint", IPFP)
        self.assertEqual(seen["text"], "IP = {IPNET}.{iphost}")
        self.assertEqual(got.label_joins, {"IP": "{IPNET}.{IPHOST}", "NET": "{IPNET}.0"})
        self.assertEqual(self.p.blocks[IPFP].label_joins, got.label_joins)
        self.assertIn("NET", M.footprint_attrs(self.now(self.a).defn))
        # (a footprint made a symbol leaves them)
        sym, _pins = LP.block_with_details(d, {"kind": "symbol"})
        self.assertEqual(sym.label_joins, {})


if __name__ == "__main__":
    unittest.main()


class StackedRatingsBeside(unittest.TestCase):
    def test_a_line_on_the_label_beside_stacked_ratings(self):
        # (an attribute on the label of a footprint whose block also stacks ratings: the
        # stack's count was reused for the label's keys, and drawing it failed)
        fp = M.BlockDef("Stacked 0835", "footprint",
                        [M.Polyline([(0, 0), (3, 0), (3, 4), (0, 4)], True)],
                        attr_texts=[{"attr": "HP", "pos": (1.5, -0.2), "height": 0.08,
                                     "stack": True},
                                    {"attr": "FLA", "pos": (1.5, -0.4), "height": 0.08,
                                     "stack": True},
                                    {"attr": "IPA", "pos": (0.0, -1.0), "height": 0.08}])
        e = M.Insert(fp.name, (0, 0), defn=fp, label="tag,IPA",
                     attrs={"TAG": "VFD1", "HP": "5", "FLA": "7.6", "IPA": "10.0.0.5"})
        self.assertEqual([s[0] for s in e.attr_spots()], ["HP", "FLA"])
        self.assertEqual([t.text for _k, t in e.label_texts()], ["VFD1", "10.0.0.5"])
