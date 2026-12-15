"""What a copy shows (the owner, Dec 12 2026): a single-level terminal's footprint shows its tag
alone, TB1, its number kept ("I just don't need a single level to have a -1 on the label");
a symbol can show any of its attributes under its tag, none to start ("Keep the default to just
the tag name, but please allow me to display the other attributes as needed"); and a symbol
block's Joined lines, as a footprint's (an IP address from IPNET and IPHOST)."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QCheckBox, QDialog

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import props_panel

TB_FP = "Terminal block 2.5 mm2 (#12 AWG)"


class TerminalNumberOnTheTagLine(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.panel = self.p.make_sheet("Panel", "panel")
        with self.p.edit("setup") as ed:
            ed.add_sheet(self.panel)
        self.v.show_sheet(self.panel.id)

    def tearDown(self):
        if self.v.cmd is not None:
            self.v.cmd.finish()
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, at="5,5"):
        before = set(self.panel.entities)
        self.v.run(C.InsertCmd, self.win.library.get("footprint", TB_FP), {})
        type_in(self.v, at)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        got = [e for i, e in self.panel.entities.items() if i not in before]
        self.assertEqual(len(got), 1)
        return got[0]

    def tag(self, e, typed):
        with self.p.edit("tag") as ed:
            ed.change(self.panel, e.copy(attrs=dict(e.attrs, TAG=typed, TERM="1")))
        return self.panel.entities[e.id]

    def test_placed_shows_the_tag_alone(self):
        e = self.tag(self.place(), "TB1")
        self.assertEqual(e.attrs.get("TERM"), "1")          # (kept, for panel wiring)
        self.assertEqual(e.label_value("tag"), "TB1")
        # (kept through save and open)
        path = os.path.join(tempfile.mkdtemp(), "t.kzcad")
        self.p.save(path, backups=0)
        q = M.Project.load(path)
        back = next(s for s in q.sheets if s.title == "Panel").entities[e.id]
        self.assertEqual(back.label_value("tag"), "TB1")

    def test_ticked_shows_its_number_and_a_group_its_number_alone(self):
        e = self.tag(self.place(), "TB1")
        fields = props_panel.footprint_lines(self.win, self.p, self.panel, [e])
        f = next(f for f in fields if f.key == "label_TERMNUM")
        self.assertFalse(f.get(e))
        with self.p.edit("tick") as ed:
            f.put(ed, self.panel, e, True)
        e = self.panel.entities[e.id]
        self.assertEqual(e.label_value("tag"), "TB1-1")
        g = e.copy(attrs=dict(e.attrs, STRIPGRP="1"), hidden=["TERM"])
        self.assertEqual(g.label_value("tag"), "1")         # (in a strip group: as before)

    def test_one_from_before_keeps_its_number(self):
        d = self.win.library.get("footprint", TB_FP)
        with self.p.edit("old") as ed:
            ed.block(d)
            e = ed.add(self.panel, M.Insert(TB_FP, (2, 2), defn=self.p.blocks[TB_FP],
                                            attrs={"TAG": "TB1", "TERM": "4"}, label="tag"))
        self.assertEqual(e.label_value("tag"), "TB1-4")


class SymbolAttributesShown(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Relay coil"), {})
        type_in(self.v, "3,6")
        while self.v.cmd is not None:
            self.v.cmd.enter()
        self.coil = self.s.inserts()[0]
        with self.p.edit("attrs") as ed:
            ed.change(self.s, self.coil.copy(attrs=dict(
                self.coil.attrs, MFR="ALLEN-BRADLEY", CAT="700-HC14Z24", IPA="10")))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def now(self):
        return self.s.entities[self.coil.id]

    def texts(self):
        return [t.text for t in self.now().world_entities() if isinstance(t, M.Text)]

    def test_only_the_tag_to_start(self):
        e = self.now()
        self.assertEqual(e.extra_keys(), [])
        self.assertNotIn("ALLEN-BRADLEY", self.texts())
        self.assertIn("MFR", M.symbol_extras(e))
        self.assertIn("IPA", M.symbol_extras(e))
        self.assertNotIn("DEV", M.symbol_extras(e))

    def test_ticked_in_its_window_shows_under_the_tag(self):
        def tick(dlg):
            for n in ("MFR", "CAT"):
                dlg.findChild(QCheckBox, "extra_" + n).setChecked(True)
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", tick):
            self.win.edit_attributes(self.now())
        e = self.now()
        self.assertEqual(e.extra_keys(), ["MFR", "CAT"])
        self.assertIn("ALLEN-BRADLEY", self.texts())
        t = e.tag_text()
        spots = {k: q for k, q, _a, _d in e.attr_spots()}
        # (one under the other, below the tag, at its height)
        self.assertLess(spots["MFR"][1], t.pos[1])
        self.assertLess(spots["CAT"][1], spots["MFR"][1])
        self.assertAlmostEqual(spots["MFR"][0], t.pos[0])
        # (a grip each: dragged, it keeps its place)
        names = [n for n, _q in e.text_grips()]
        self.assertIn("MFR", names)
        i = names.index("MFR") + 1
        moved = e.with_grip(i, (9.0, 9.0))
        got = {k: q for k, q, _a, _d in moved.attr_spots()}["MFR"]
        self.assertAlmostEqual(got[0], 9.0)
        self.assertAlmostEqual(got[1], 9.0)

    def test_show_or_hide_attributes_ticks_them_on_several(self):
        with self.p.edit("second") as ed:
            other = ed.add(self.s, M.Insert(self.coil.block, (6.0, 6.0), defn=self.coil.defn,
                                            attrs={"TAG": "CR9", "CAT": "700-X"}, tag_h=0.1))
        ins = [self.now(), self.s.entities[other.id]]

        def tick(dlg):
            dlg.findChild(QCheckBox, "show_CAT").setChecked(True)
            return QDialog.Accepted
        from kanzonascad import dialogs
        with mock.patch.object(QDialog, "exec", tick):
            self.assertTrue(dialogs.attribute_visibility(self.win, self.p, self.s, ins))
        for e in ins:
            self.assertEqual(self.s.entities[e.id].extra_keys(), ["CAT"])

    def test_saved_and_in_a_dxf(self):
        with self.p.edit("show") as ed:
            ed.change(self.s, self.now().copy(label="CAT"))
        path = os.path.join(tempfile.mkdtemp(), "t.kzcad")
        self.p.save(path, backups=0)
        q = M.Project.load(path)
        self.assertEqual(q.sheets[0].entities[self.coil.id].extra_keys(), ["CAT"])
        from kanzonascad import fileio
        out = os.path.join(tempfile.mkdtemp(), "t.dxf")
        fileio.export_dxf(self.p, self.s, out)
        import ezdxf
        doc = ezdxf.readfile(out)
        att = {a.dxf.tag: a for ref in doc.modelspace().query("INSERT")
               for a in ref.attribs}
        self.assertEqual(att["CAT"].dxf.text, "700-HC14Z24")
        self.assertFalse(att["CAT"].is_invisible)


class SymbolJoinedLines(unittest.TestCase):
    NAME = "Test networked relay"

    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        d = M.BlockDef(self.NAME, "symbol", [M.Polyline([(0, 0), (1, 0), (1, 1), (0, 1)], True)],
                       pins=[{"name": "1", "pos": (0.0, 0.5)}, {"name": "2", "pos": (1.0, 0.5)}],
                       tag_pos=(0.5, 1.2), prefix="CR", role="device",
                       label_joins={"ip": "{IPNET}.{IPHOST}"})
        with self.p.edit("block") as ed:
            ed.block(d)
            self.a = ed.add(self.s, M.Insert(self.NAME, (3, 3), defn=self.p.blocks[self.NAME],
                                             attrs={"TAG": "CR1", "IPNET": "192.168.1",
                                                    "IPHOST": "21"}, tag_h=0.1))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_offered_and_shown(self):
        e = self.s.entities[self.a.id]
        self.assertIn("IP", M.symbol_extras(e))
        self.assertEqual(e.shown_value("IP"), "192.168.1.21")
        with self.p.edit("show") as ed:
            ed.change(self.s, e.copy(label="IP"))
        e = self.s.entities[self.a.id]
        texts = [t.text for t in e.world_entities() if isinstance(t, M.Text)]
        self.assertIn("192.168.1.21", texts)
        # (each copy its own 4th number, typed on it)
        with self.p.edit("host") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, IPHOST="22")))
        e = self.s.entities[self.a.id]
        self.assertIn("192.168.1.22", [t.text for t in e.world_entities()
                                       if isinstance(t, M.Text)])

    def test_block_properties_takes_them_for_a_symbol(self):
        from PySide6.QtWidgets import QPlainTextEdit
        from kanzonascad.library_panel import block_details_dialog
        seen = {}

        def look(dlg):
            box = dlg.findChild(QPlainTextEdit, "label_joins")
            seen["enabled"] = box.isEnabled()
            box.setPlainText("IP = {IPNET}.{IPHOST}\nNET = {IPNET}")
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", look):
            got = block_details_dialog(self.win, self.win.library, "symbol",
                                       self.p.blocks[self.NAME])
        self.assertTrue(seen["enabled"])
        self.assertEqual(got["label_joins"], {"IP": "{IPNET}.{IPHOST}", "NET": "{IPNET}"})
        # (and the block made from the answers keeps them: until 0.37.19 a symbol's were
        # dropped there, the owner's PLC, Dec 15 2026, "it didn't take")
        from kanzonascad.library_panel import block_with_details
        new, _pins = block_with_details(self.p.blocks[self.NAME], got)
        self.assertEqual(new.label_joins, {"IP": "{IPNET}.{IPHOST}", "NET": "{IPNET}"})
        self.assertEqual(M.BlockDef.from_dict(new.to_dict()).label_joins, new.label_joins)


if __name__ == "__main__":
    unittest.main()
