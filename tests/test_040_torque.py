"""Torque specs (0.40; the owner, Dec 18 2026, from Benji's request): kept with the part as the
master, copied onto each device placed or assigned with it and changeable there, shown in N·m
and lb-in at once whichever was typed, and listed in a report (Reports > Torque
specifications..., and a report sheet)."""
import os
import tempfile
import unittest

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QTableWidget

from tests.util import APP, window

from kanzonascad import fileio, partsassign
from kanzonascad import model as M
from kanzonascad import report_sheets as RS
from kanzonascad import torque as T
from kanzonascad.library import Part

# (a contactor's specs, as a catalog gives them: its power and its coil terminals)
SPECS = [{"pins": "L1-L3, T1-T3", "min": 2.5, "max": 3.0, "unit": "Nm", "note": ""},
         {"pins": "A1, A2", "min": 7, "max": 9, "unit": "lbin", "note": "14-12 AWG"}]


def contactor():
    return M.BlockDef("Contactor", "symbol", [M.Line((0, 0), (0, 0.5))],
                      [{"name": "A1", "pos": (0, 0)}, {"name": "A2", "pos": (0, 0.5)}],
                      prefix="M", role="parent")


def outline(name):
    return M.BlockDef(name, "footprint", [M.Polyline([(0, 0), (1, 0), (1, 2), (0, 2)],
                                                     closed=True)])


class TorqueValuesTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(T.parse("0.5"), (0.5, None))
        self.assertEqual(T.parse("0.5-0.6"), (0.5, 0.6))
        self.assertEqual(T.parse("4,4 \u2013 5,3"), (4.4, 5.3))
        self.assertEqual(T.parse("9 to 7"), (7.0, 9.0))     # (put in order)
        self.assertEqual(T.parse("3-3"), (3.0, None))
        for bad in ("", "x", "-1", "0", "1-2-3", "1-x"):
            self.assertIsNone(T.parse(bad), bad)

    def test_both_units(self):
        # (1 lbf·in = 0.112984829 N·m, NIST SP 811 App. B)
        r = T.clean({"min": 0.5, "max": 0.6, "unit": "Nm"})
        self.assertEqual((T.shown(r, "Nm"), T.shown(r, "lbin")), ("0.5-0.6", "4.4-5.3"))
        r = T.clean({"min": 7, "unit": "lbin"})
        self.assertEqual((T.shown(r, "Nm"), T.shown(r, "lbin")), ("0.79", "7"))
        r = T.clean({"min": 1.25, "unit": "Nm"})
        self.assertEqual(T.shown(r, "Nm"), "1.25")          # (its own places kept)

    def test_kept_as_typed_no_drift(self):
        # (typed in lb-in, it stays exactly that however often it is written and read)
        rows = [T.clean({"min": 7, "unit": "lbin"})]
        for _i in range(20):
            rows = T.read(T.written({}, rows))
        self.assertEqual(rows[0]["min"], 7.0)
        self.assertEqual(rows[0]["unit"], "lbin")

    def test_read_and_clean(self):
        self.assertEqual(T.read({}), [])
        self.assertEqual(T.read({"TORQUE": "not json"}), [])
        self.assertEqual(T.read({"TORQUE": '[{"min": "x"}, {"min": 2, "max": 1}]'}),
                         [{"pins": "", "min": 1.0, "max": 2.0, "unit": "Nm", "note": ""}])
        self.assertNotIn("TORQUE", T.written({"TORQUE": "x"}, []))

    def test_tag_runs(self):
        self.assertEqual(T.tag_runs(["TB1-3", "TB1-1", "TB1-2", "TB1-5", "M2", "M1", "CR1"]),
                         "CR1, M1, M2, TB1-1 to TB1-3, TB1-5")


class TorqueModelTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        with self.p.edit("blocks") as ed:
            ed.block(contactor())
            self.devs = [ed.add(self.s, M.Insert("Contactor", (2 + i, 2), attrs={
                "TAG": "M%d" % (i + 1), "DEV": "m%d" % i, "TAG_LOCK": "1"},
                defn=self.p.blocks["Contactor"])) for i in range(3)]
        self.part = Part(manufacturer="Maker", catalog="CT-9", symbol="Contactor",
                         torque=T.text(SPECS))

    def assign(self, ents):
        with self.p.edit("Assign part") as ed:
            return partsassign.assign(ed, self.p, self.s, ents, self.part)

    def test_the_part_is_the_master(self):
        self.assertEqual(T.read(self.part.attrs()), [T.clean(x) for x in SPECS])
        self.assertEqual(Part.from_dict(self.part.to_dict()).torque, self.part.torque)
        self.assertEqual(self.assign(self.devs), 3)
        for d in self.devs:
            self.assertEqual(T.read(self.s.entities[d.id].attrs), [T.clean(x) for x in SPECS])
        # (Save to library as part takes a device's specs)
        made, why = partsassign.part_from(self.p, self.s.entities[self.devs[0].id])
        self.assertIsNone(why)
        self.assertEqual(T.read({"TORQUE": made.torque}), [T.clean(x) for x in SPECS])

    def test_the_report(self):
        self.assign(self.devs)
        # (M3 changed on its own: a line of its own)
        e = self.s.entities[self.devs[2].id]
        mine = [dict(SPECS[0], min=3.5, max=None)]
        with self.p.edit("Attributes") as ed:
            ed.change(self.s, e.copy(attrs=T.written(e.attrs, mine)))
        head, rows = T.table(self.p)
        self.assertEqual(head[:4], ["Tags", "Manufacturer", "Catalog number", "Terminals"])
        self.assertEqual(rows, [
            ["M1, M2", "Maker", "CT-9", "L1-L3, T1-T3", "2.5-3", "22.1-26.6", ""],
            ["", "", "", "A1, A2", "0.79-1.02", "7-9", "14-12 AWG"],
            ["M3", "Maker", "CT-9", "L1-L3, T1-T3", "3.5", "31", ""]])
        self.assertIn("torque", RS.kinds())
        self.assertEqual(RS.table(self.p, "torque"), (head, rows))

    def test_a_footprint_linked_to_its_device_once(self):
        self.assign(self.devs[:1])
        panel = self.p.make_sheet("Panel")
        panel.kind = "panel"
        with self.p.edit("fp") as ed:
            ed.add_sheet(panel, 1)
            ed.block(outline("CT outline"))
            ed.add(panel, M.Insert("CT outline", (1, 1), attrs=T.written(
                {"TAG": "M1", "PARENT": "m0", "CAT": "CT-9"}, [{"min": 9, "unit": "Nm"}]),
                defn=self.p.blocks["CT outline"]))
            # (a panel part with no schematic device: its own specs)
            ed.add(panel, M.Insert("CT outline", (4, 1), attrs=T.written(
                {"TAG": "PS1", "CAT": "PSU-1"}, [{"min": 0.6, "unit": "Nm"}]),
                defn=self.p.blocks["CT outline"]))
        rows = T.rows(self.p)
        self.assertEqual([r[0] for r in rows if r[0]], ["M1", "PS1"])
        self.assertEqual(rows[0][4], "2.5-3")       # (the device's, not its footprint's)

    def test_kept_in_the_project_not_in_a_dxf(self):
        self.assign(self.devs)
        path = os.path.join(tempfile.mkdtemp(), "t.kzcad")
        self.p.save(path)
        q = M.Project.load(path)
        dev = [e for e in q.sheets[0].inserts() if e.attrs.get("DEV") == "m0"][0]
        self.assertEqual(T.read(dev.attrs), [T.clean(x) for x in SPECS])
        dxf = os.path.join(tempfile.mkdtemp(), "t.dxf")
        fileio.export_dxf(self.p, self.s, dxf)
        with open(dxf, encoding="utf-8", errors="replace") as f:
            self.assertNotIn("TORQUE", f.read())

    def test_report_sheet(self):
        self.assign(self.devs)
        with self.p.edit("Report sheet") as ed:
            RS.update(ed, self.p, "torque", self.s)
        made = [s for s in self.p.sheets if s.report == "torque"]
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0].title, "Torque Specifications")
        texts = {e.text for e in made[0].entities.values() if isinstance(e, M.Text)}
        self.assertTrue({"M1 to M3", "CT-9", "2.5-3", "22.1-26.6", "14-12 AWG"} <= texts,
                        texts)


class TorqueWindowTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()
        self.part = Part(manufacturer="Maker", catalog="CT-9", symbol="Contactor",
                         torque=T.text(SPECS))
        self.win.library.save_part(self.part)
        with self.p.edit("setup") as ed:
            ed.block(contactor())
            self.dev = ed.add(self.s, M.Insert("Contactor", (2, 2), attrs=dict(
                {"TAG": "M1", "DEV": "m0", "TAG_LOCK": "1"}, **self.part.attrs()),
                defn=self.p.blocks["Contactor"]))

    def tearDown(self):
        self.win.library.delete_part(self.part.id)
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_typing_one_unit_fills_the_other(self):
        from kanzonascad.torque_ui import TorqueTable
        t = TorqueTable([], None)
        t.add_blank()
        t.table.item(0, 2).setText("7-9")
        self.assertEqual(t.table.item(0, 1).text(), "0.79-1.02")
        self.assertEqual(t.rows(), [T.clean({"min": 7, "max": 9, "unit": "lbin"})])
        t.table.item(0, 1).setText("0.5")
        self.assertEqual(t.table.item(0, 2).text(), "4.4")
        self.assertEqual(t.rows(), [T.clean({"min": 0.5, "unit": "Nm"})])
        t.table.item(0, 1).setText("")
        self.assertEqual(t.table.item(0, 2).text(), "")
        self.assertEqual(t.rows(), [])
        t.deleteLater()

    def test_the_device_overrides_and_goes_back(self):
        from kanzonascad import library_panel
        seen = {}

        def change():
            dlg = QApplication.activeModalWidget()
            t = dlg.findChild(QTableWidget, "torque_specs")
            state = dlg.findChild(QLabel, "torque_state")
            seen["first"] = (t.rowCount(), t.item(0, 1).text(), t.item(1, 2).text(),
                             state.text())
            t.item(0, 1).setText("4")
            seen["after"] = (t.item(0, 2).text(), state.text())
            dlg.accept()
        QTimer.singleShot(0, change)
        out = library_panel.attributes_dialog(self.win, self.win.library, self.dev, self.p,
                                              self.s)
        self.assertEqual(seen, {"first": (2, "2.5-3", "7-9", "Same as its part"),
                                "after": ("35.4", "Changed on this device")})
        self.assertEqual(T.read(out)[0]["min"], 4.0)
        self.assertEqual(T.read(out)[1], T.clean(SPECS[1]))
        with self.p.edit("Attributes") as ed:
            ed.change(self.s, self.dev.copy(attrs=out))
        # (the part itself unchanged: the device's override is its own)
        self.assertEqual(T.read(self.win.library.part(self.part.id).attrs()),
                         [T.clean(x) for x in SPECS])

        def back():
            dlg = QApplication.activeModalWidget()
            dlg.findChild(QPushButton, "torque_use_the_parts").click()
            seen["back"] = dlg.findChild(QLabel, "torque_state").text()
            dlg.accept()
        QTimer.singleShot(0, back)
        out = library_panel.attributes_dialog(self.win, self.win.library,
                                              self.s.entities[self.dev.id], self.p, self.s)
        self.assertEqual(seen["back"], "Same as its part")
        self.assertEqual(T.read(out), [T.clean(x) for x in SPECS])

    def test_the_part_window(self):
        from kanzonascad import library_panel

        def edit():
            dlg = QApplication.activeModalWidget()
            t = dlg.findChild(QTableWidget, "torque_specs")
            seen.append(t.rowCount())
            self.assertIsNone(dlg.findChild(QPushButton, "torque_use_the_parts"))
            t.removeRow(1)
            dlg.accept()
        seen = []
        QTimer.singleShot(0, edit)
        got = library_panel.part_dialog(self.win, self.win.library, self.part)
        self.assertEqual(seen, [2])
        self.assertEqual(T.read({"TORQUE": got.torque}), [T.clean(SPECS[0])])

    def test_the_report_window(self):
        seen = {}

        def look():
            dlg = QApplication.activeModalWidget()
            t = dlg.findChild(QTableWidget, "report_table")
            seen["cells"] = (t.rowCount(), t.item(0, 0).text(), t.item(0, 5).text())
            dlg.reject()
        QTimer.singleShot(0, look)
        self.win.show_torque()
        self.assertEqual(seen["cells"], (2, "M1", "22.1-26.6"))


if __name__ == "__main__":
    unittest.main()
