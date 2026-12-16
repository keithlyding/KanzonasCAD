"""Add part: parts bought with a device that its symbol doesn't draw, each a line of the bill
of materials, and those ticked Footprint drawn by a footprint of their own under the device's
tag (the owner, Dec 15 2026, from Benji's 4-pole fused disconnect: "one footprint", "separate
BOM lines"; his Check project said "2 footprints of DS201"). Both ways: an extra part on the
device, or the add-on drawn as a contact with a catalog number of its own."""
import json
import os
import tempfile
import unittest

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QTableWidget

from tests.util import APP, window, type_in

from kanzonascad import addparts, bom, checks, dupes, fileio
from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import partsassign
from kanzonascad.library import Part

RA, MERSEN = "Allen-Bradley", "Mersen"
# (Benji's list for the 4-pole disconnect, the 3-pole 194R-J30-1753 its device)
BENJI = [
    {"qty": 1, "mfr": RA, "cat": "194R-30-NJ", "desc": "4th pole", "fp": True},
    {"qty": 1, "mfr": RA, "cat": "194R-PY", "desc": "Handle"},
    {"qty": 1, "mfr": RA, "cat": "194R-S1", "desc": "Shaft"},
    {"qty": 1, "mfr": RA, "cat": "194-30-C3", "desc": "Terminal shield, 3 poles"},
    {"qty": 1, "mfr": RA, "cat": "194-30-C1", "desc": "Terminal shield, 1 pole"},
    {"qty": 1, "mfr": RA, "cat": "800F-X10", "desc": "Monitor contact"},
    {"qty": 4, "mfr": MERSEN, "cat": "AJT30", "desc": "Fuse, 30A class J"},
]


def disconnect():
    return M.BlockDef("Disconnect", "symbol", [M.Line((0, 0), (0, 0.5))],
                      [{"name": "1", "pos": (0, 0)}, {"name": "2", "pos": (0, 0.5)}],
                      prefix="DS", role="parent")


def pole_contact():
    return M.BlockDef("DS pole", "symbol", [M.Line((0, 0), (0.2, 0))], prefix="DS",
                      role="child", contact="NO")


def footprint(name, cat=""):
    return M.BlockDef(name, "footprint", [M.Polyline([(0, 0), (1, 0), (1, 2), (0, 2)],
                                                     closed=True)], catalog=cat)


class AddPartModelTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        self.panel = self.p.make_sheet("Panel")
        self.panel.kind = "panel"
        with self.p.edit("blocks") as ed:
            ed.add_sheet(self.panel, 1)
            for d in (disconnect(), pole_contact(), footprint("DS 3P", "194R-J30-1753"),
                      footprint("DS 4th pole", "194R-30-NJ")):
                ed.block(d)
            a = addparts.written({"TAG": "DS201", "DEV": "ds", "MFR": RA, "TAG_LOCK": "1",
                                  "CAT": "194R-J30-1753", "DESC": "Disconnect, 30A"}, BENJI)
            self.ds = ed.add(self.s, M.Insert("Disconnect", (2, 2), attrs=a,
                                              defn=self.p.blocks["Disconnect"]))

    def fp(self, block, addon="", cat=None, at=(2, 2)):
        a = {"TAG": "DS201", "PARENT": "ds", "MFR": RA,
             "CAT": cat or self.p.blocks[block].catalog}
        if addon:
            a["ADDON"] = addon
        with self.p.edit("fp") as ed:
            return ed.add(self.panel, M.Insert(block, at, attrs=a, defn=self.p.blocks[block]))

    def line(self, cat):
        got = [g for g in bom.rows(self.p) if g["cat"] == cat]
        self.assertEqual(len(got), 1, [g["cat"] for g in bom.rows(self.p)])
        return got[0]

    def titles(self, key):
        return [x.text for x in checks.run(self.p) if x.check == key]

    def test_benjis_bill_of_materials(self):
        self.fp("DS 3P")
        self.fp("DS 4th pole", "194R-30-NJ", at=(5, 2))
        ds = self.line("194R-J30-1753")
        self.assertEqual((ds["qty"], ds["tags"]), (1, ["DS201"]))
        for want in BENJI:
            g = self.line(want["cat"])
            self.assertEqual(g["qty"], want["qty"], want["cat"])
            self.assertEqual(g["tags"], ["DS201"] * want["qty"])
            self.assertEqual(g["mfr"], want["mfr"])
            self.assertIn("for 194R-J30-1753", g["desc"])
        # (the 4th pole once: its footprint is the part's, not a second one)
        self.assertEqual(sum(g["qty"] for g in bom.rows(self.p) if g["kind"] == "part"), 11)

    def test_for_the_catalog_number_on_its_footprint_only(self):
        # (the device's catalog number on its panel footprint only, as on the owner's E-stop:
        # its extra parts are "for" it, as its own line is, not for its description)
        with self.p.edit("no cat") as ed:
            e = self.s.entities[self.ds.id]
            ed.change(self.s, e.copy(attrs={k: v for k, v in e.attrs.items()
                                            if k not in ("CAT", "MFR")}))
        self.fp("DS 3P")
        self.assertEqual(self.line("194R-J30-1753")["tags"], ["DS201"])
        self.assertIn("for 194R-J30-1753", self.line("194R-PY")["desc"])

    def test_two_footprints_are_not_duplicates(self):
        self.fp("DS 3P")
        self.fp("DS 4th pole", "194R-30-NJ", at=(5, 2))
        self.assertEqual(dupes.footprints(self.p), {})
        self.assertEqual(self.titles("dup_footprints"), [])
        # (a second footprint of the device itself still is one)
        self.fp("DS 3P", at=(8, 2))
        self.assertEqual(list(dupes.footprints(self.p)), ["DS201"])
        # (and so is a second footprint of the same extra part)
        self.fp("DS 4th pole", "194R-30-NJ", at=(11, 2))
        self.assertEqual(sorted(dupes.footprints(self.p)), ["DS201", "DS201 (194R-30-NJ)"])

    def test_an_extra_part_waiting_for_its_footprint(self):
        self.fp("DS 3P")
        self.assertEqual(self.titles("no_footprint"),
                         ["DS201's 194R-30-NJ has no footprint on a panel sheet"])
        self.fp("DS 4th pole", "194R-30-NJ", at=(5, 2))
        self.assertEqual(self.titles("no_footprint"), [])

    def test_a_part_taken_off_leaves_its_footprint_lost(self):
        self.fp("DS 3P")
        f = self.fp("DS 4th pole", "194R-30-NJ", at=(5, 2))
        ds = self.s.entities[self.ds.id]
        with self.p.edit("off") as ed:
            ed.change(self.s, ds.copy(attrs=addparts.written(ds.attrs, BENJI[1:])))
        self.assertEqual(self.titles("lost_device"),
                         ["Footprint DS201 (194R-30-NJ): DS201 has no part 194R-30-NJ"])
        self.assertEqual([e.id for _s, e, _t, _c in addparts.lost(self.p)], [f.id])
        # (framed orange on its panel sheet with the footprints of no device: the sweep, 0.39,
        # seed 11907, step 1659)
        from kanzonascad import missing_fp
        sh = next(x for x in self.p.sheets if f.id in x.entities and x.entities[f.id] is not None
                  and x.kind == "panel")
        self.assertIn(sh.entities[f.id].bbox(), missing_fp.marks(self.p, sh))
        # (still bought: a part of its own on the bill of materials until it's sorted out)
        self.assertEqual(self.line("194R-30-NJ")["qty"], 1)

    def test_the_add_on_drawn_as_a_contact(self):
        # (the other way: the 4th pole drawn on the schematic as the disconnect's contact,
        # with its own catalog number, and its own footprint)
        ds = self.s.entities[self.ds.id]
        with self.p.edit("no extras") as ed:
            ed.change(self.s, ds.copy(attrs=addparts.written(ds.attrs, [])))
            ed.add(self.s, M.Insert("DS pole", (2, 4), attrs={
                "TAG": "DS201", "PARENT": "ds", "MFR": RA, "CAT": "194R-30-NJ"},
                defn=self.p.blocks["DS pole"]))
        self.fp("DS 3P")
        self.fp("DS 4th pole", "194R-30-NJ", at=(5, 2))
        self.assertEqual(dupes.footprints(self.p), {})
        self.assertEqual(self.titles("lost_device"), [])
        self.assertEqual(self.line("194R-30-NJ")["qty"], 1)
        self.assertEqual(self.line("194R-J30-1753")["qty"], 1)

    def test_kept_in_the_project_not_in_a_dxf(self):
        path = os.path.join(tempfile.mkdtemp(), "ds.kzcad")
        self.p.save(path)
        q = M.Project.load(path)
        dev = [e for e in q.sheets[0].inserts() if e.attrs.get("DEV") == "ds"][0]
        self.assertEqual(addparts.read(dev.attrs), [addparts.clean(x) for x in BENJI])
        dxf = os.path.join(tempfile.mkdtemp(), "ds.dxf")
        fileio.export_dxf(self.p, self.s, dxf)
        with open(dxf, encoding="utf-8", errors="replace") as f:
            text = f.read()
        self.assertNotIn("ADDPARTS", text)
        self.assertNotIn("194R-PY", text)

    def test_read_and_clean(self):
        self.assertEqual(addparts.read({}), [])
        self.assertEqual(addparts.read({"ADDPARTS": "not json"}), [])
        got = addparts.read({"ADDPARTS": json.dumps([{"qty": "0", "cat": "X", "fp": 1},
                                                     {"qty": "", "mfr": "M"}])})
        # (a quantity under 1 is 1; a row with nothing to buy is left out)
        self.assertEqual(got, [{"qty": 1, "mfr": "", "cat": "X", "desc": "", "fp": True}])
        self.assertNotIn("ADDPARTS", addparts.written({"ADDPARTS": "x"}, []))

    def test_library_part_carries_them(self):
        extras = addparts.written({}, BENJI)["ADDPARTS"]
        part = Part(manufacturer=RA, catalog="194R-J30-1753", symbol="Disconnect",
                    extras=extras)
        self.assertEqual(addparts.read(part.attrs()), [addparts.clean(x) for x in BENJI])
        self.assertEqual(Part.from_dict(part.to_dict()).extras, extras)
        # (Save to library as part keeps them, its footprint the device's own)
        self.fp("DS 3P")
        self.fp("DS 4th pole", "194R-30-NJ", at=(5, 2))
        made, why = partsassign.part_from(self.p, self.s.entities[self.ds.id])
        self.assertIsNone(why)
        self.assertEqual(made.footprint, "DS 3P")
        self.assertEqual(addparts.read({"ADDPARTS": made.extras}),
                         [addparts.clean(x) for x in BENJI])


class AddPartInsertTest(unittest.TestCase):
    """Placing the footprints: the add-on's footprint goes under the device's tag as its extra
    part, offered first when its catalog number is the part's, or by its tag typed."""

    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s = self.v.sheet()
        self.panel = self.p.make_sheet("Panel")
        self.panel.kind = "panel"
        with self.p.edit("setup") as ed:
            ed.add_sheet(self.panel, 1)
            ed.block(disconnect())
            a = addparts.written({"TAG": "DS201", "DEV": "ds", "MFR": RA, "TAG_LOCK": "1",
                                  "CAT": "194R-J30-1753"}, BENJI)
            ed.add(self.s, M.Insert("Disconnect", (2, 2), attrs=a,
                                    defn=self.p.blocks["Disconnect"]))
        self.v.show_sheet(self.panel.id)
        self.said = []
        self.v.messaged.connect(self.said.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, defn, at, *keys):
        before = set(self.panel.entities)
        self.v.run(C.InsertCmd, defn, {})
        type_in(self.v, at, *keys)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return [e for i, e in self.panel.entities.items() if i not in before][0]

    def test_the_4th_pole_offered_by_its_catalog_number(self):
        main = self.place(footprint("DS 3P", "194R-J30-1753"), "3,3")
        self.assertEqual((main.attrs["TAG"], main.attrs.get("ADDON")), ("DS201", None))
        pole = self.place(footprint("DS 4th pole", "194R-30-NJ"), "6,3")
        self.assertEqual(pole.attrs["TAG"], "DS201")
        self.assertEqual(pole.attrs["PARENT"], "ds")
        self.assertEqual(pole.attrs["ADDON"], "194R-30-NJ")
        self.assertEqual(pole.attrs["CAT"], "194R-30-NJ")     # (not the device's)
        self.assertTrue(any("DS201's 194R-30-NJ" in t for t in self.said), self.said)
        self.assertEqual(dupes.footprints(self.p), {})
        self.assertEqual(addparts.open_slots(self.p), [])

    def test_a_footprint_of_no_part_typed_with_its_tag(self):
        self.place(footprint("DS 3P", "194R-J30-1753"), "3,3")
        # (a plain outline with no catalog number: DS201 has its footprint, and one part
        # waiting for one: this is it)
        pole = self.place(footprint("Outline"), "6,3", "DS201")
        self.assertEqual(pole.attrs.get("ADDON"), "194R-30-NJ")
        self.assertEqual(pole.attrs.get("CAT"), "194R-30-NJ")

    def test_the_contacts_footprint_typed_with_its_tag(self):
        # (the 4th pole as the disconnect's contact, no extra parts: a plain outline typed
        # DS201 after the device's footprint is the contact's part)
        dev = [e for e in self.s.inserts() if e.attrs.get("DEV") == "ds"][0]
        with self.p.edit("contact") as ed:
            ed.change(self.s, dev.copy(attrs=addparts.written(dev.attrs, [])))
            ed.block(pole_contact())
            ed.add(self.s, M.Insert("DS pole", (2, 4), attrs={
                "TAG": "DS201", "PARENT": "ds", "MFR": RA, "CAT": "194R-30-NJ"},
                defn=self.p.blocks["DS pole"]))
        self.place(footprint("DS 3P", "194R-J30-1753"), "3,3")
        pole = self.place(footprint("Outline"), "6,3", "DS201")
        self.assertEqual(pole.attrs.get("ADDON"), "194R-30-NJ")
        self.assertEqual(dupes.footprints(self.p), {})

    def test_the_device_first_then_its_part(self):
        # (the 4th pole's footprint placed before the disconnect's: it is the device's own
        # until the device has one)
        first = self.place(footprint("DS 4th pole", "194R-30-NJ"), "6,3", "DS201")
        self.assertIsNone(first.attrs.get("ADDON"))

    def test_the_window(self):
        dev = [e for e in self.s.inserts() if e.attrs.get("DEV") == "ds"][0]
        from kanzonascad import library_panel
        seen = {}

        def answer():
            dlg = QApplication.activeModalWidget()
            t = dlg.findChild(QTableWidget, "extra_parts")
            seen["rows"] = t.rowCount()
            seen["fuse"] = (t.item(6, 0).text(), t.item(6, 2).text())
            t.removeRow(1)                          # (no handle)
            dlg.accept()
        QTimer.singleShot(0, answer)
        out = library_panel.attributes_dialog(self.win, self.win.library, dev, self.p, self.s)
        self.assertEqual(seen, {"rows": 7, "fuse": ("4", "AJT30")})
        self.assertEqual([x["cat"] for x in addparts.read(out)],
                         [x["cat"] for x in BENJI if x["cat"] != "194R-PY"])


if __name__ == "__main__":
    unittest.main()
