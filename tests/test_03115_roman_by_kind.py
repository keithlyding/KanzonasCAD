"""Roman page numbers by kind of sheet (the owner, Dec 2 2026: "Some stuff may want roman
numerals as well, like report pages, title pages, BOM"; ticks per kind in Project properties),
and each sheet's own choice over them ("overridable on individual sheet properties")."""
import os
import tempfile
import unittest

from tests.util import APP, window

from kanzonascad import model as M


class RomanByKindTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.sch1 = self.v.sheet()
        self.cover = self.add("other", "Cover", at=0)
        self.bom = self.add("report", "Bill of materials")
        self.pnl = self.add("panel", "Panel A")
        self.sch2 = self.add("schematic", "Two")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def add(self, kind, title, at=None):
        s = self.p.make_sheet(title, kind)
        with self.p.edit("add sheet") as ed:
            ed.add_sheet(s, at) if at is not None else ed.add_sheet(s)
        return s

    def pages(self):
        return [self.p.sheet_number(s) for s in self.p.sheets]

    def settings(self, **kw):
        with self.p.edit("Project properties") as ed:
            ed.project_settings(kw)

    def test_each_kind_ticked(self):
        # cover, schematic 1, BOM, panel, schematic 2
        self.assertEqual(self.pages(), ["1", "2", "3", "4", "5"])
        self.settings(panel_roman=True)
        self.assertEqual(self.pages(), ["1", "2", "3", "i", "4"])
        self.settings(report_roman=True)
        self.assertEqual(self.pages(), ["1", "2", "i", "ii", "3"])
        self.settings(other_roman=True)
        self.assertEqual(self.pages(), ["i", "1", "ii", "iii", "2"])
        self.p.undo()
        self.assertEqual(self.pages(), ["1", "2", "i", "ii", "3"])

    def test_a_sheet_overrides_its_kind(self):
        self.settings(panel_roman=True, report_roman=True)
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.bom, roman=False)        # this report sheet: digits
            ed.sheet_meta(self.cover, roman=True)       # this other sheet: Roman
        self.assertEqual(self.pages(), ["i", "1", "2", "ii", "3"])
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.bom, roman=None)         # back to as the project
        self.assertEqual(self.pages(), ["i", "1", "ii", "iii", "2"])
        self.p.undo()
        self.assertEqual(self.pages(), ["i", "1", "2", "ii", "3"])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "r.kzcad")
            self.p.save(path)
            q = M.Project.load(path)
            self.assertEqual([q.sheet_number(s) for s in q.sheets], self.pages())

    def test_a_contents_page_roman_unless_it_says_digits(self):
        # (a table of contents is Roman whatever its kind's tick; its own 1, 2, 3 comes first,
        # as for any sheet: the battery, seed 615, met one and its check hadn't heard of it)
        with self.p.edit("contents") as ed:
            ed.sheet_meta(self.bom, report="contents")
        self.assertEqual(self.pages(), ["1", "2", "i", "3", "4"])
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.bom, roman=False)
        self.assertEqual(self.pages(), ["1", "2", "3", "4", "5"])

    def test_project_and_sheet_windows(self):
        from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog
        from kanzonascad import dialogs
        real = dialogs.QDialog.exec
        seen = {}

        def tick_reports(dlg):
            seen["boxes"] = [dlg.findChild(QCheckBox, k) is not None
                             for k in ("panel_roman", "report_roman", "other_roman")]
            dlg.findChild(QCheckBox, "report_roman").setChecked(True)
            return QDialog.Accepted

        def bom_digits(dlg):
            box = dlg.findChild(QComboBox, "sheet_roman")
            seen["choices"] = [box.itemData(i) for i in range(box.count())]
            box.setCurrentIndex(box.findData(False))
            return QDialog.Accepted
        try:
            dialogs.QDialog.exec = tick_reports
            self.win.project_properties()
            self.assertEqual(seen["boxes"], [True, True, True])
            self.assertEqual(self.pages(), ["1", "2", "i", "3", "4"])
            self.v.show_sheet(self.bom.id)
            dialogs.QDialog.exec = bom_digits
            self.win.sheet_properties()
        finally:
            dialogs.QDialog.exec = real
        self.assertEqual(seen["choices"], [None, True, False])
        self.assertIs(self.bom.roman, False)
        self.assertEqual(self.pages(), ["1", "2", "3", "4", "5"])

if __name__ == "__main__":
    unittest.main()
