"""A report of several pages lays every page out as its first, its own size included: a page
given the first page's own size but marked as following the project went back to the
project's size at its next Sheet properties, and the pages after it were renumbered with
their device tags (the long battery, 0.32, seed 6411; seed 7101)."""
import unittest

from PySide6.QtWidgets import QDialog

from tests.util import APP, window

from kanzonascad import dialogs
from kanzonascad import model as M
from kanzonascad import report_sheets

SMALL = "ANSI A (11 x 8.5)"


class ReportPagesOwnSizeTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("x") as ed:
            for i in range(80):
                d = M.BlockDef("Part %d" % i, "footprint",
                               [M.Polyline([(0, 0), (1, 0), (1, 2)], True)],
                               manufacturer="Maker", catalog="CAT-%03d" % i,
                               description="Part %d" % i)
                ed.block(d)
                ed.add(self.s, M.Insert(d.name, (1 + i % 10, 1 + i // 10),
                                        defn=self.p.blocks[d.name],
                                        attrs={"TAG": "X%d" % (i + 1)}))
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "bom")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def bom(self):
        return [s for s in self.p.sheets if s.report == "bom"]

    def test_every_page_takes_the_first_pages_own_size(self):
        self.assertNotEqual(self.p.settings["size"], SMALL)
        first = self.bom()[0]
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(first, size=SMALL, own_layout=True)
        with self.p.edit("Update report sheets") as ed:
            report_sheets.update(ed, self.p, "bom")
        pages = self.bom()
        self.assertGreater(len(pages), 1)
        for s in pages:
            self.assertEqual((s.size, s.own_layout), (SMALL, True), s.title)

    def test_sheet_properties_on_a_later_page_keeps_its_size(self):
        first = self.bom()[0]
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(first, size=SMALL, own_layout=True)
        with self.p.edit("Update report sheets") as ed:
            report_sheets.update(ed, self.p, "bom")
        second = self.bom()[1]
        count = len(self.bom())
        self.v.show_sheet(second.id)
        real = dialogs.QDialog.exec
        dialogs.QDialog.exec = lambda dlg: QDialog.Accepted
        try:
            self.win.sheet_properties()
        finally:
            dialogs.QDialog.exec = real
        self.assertEqual([s.size for s in self.bom()], [SMALL] * count)


if __name__ == "__main__":
    unittest.main()
