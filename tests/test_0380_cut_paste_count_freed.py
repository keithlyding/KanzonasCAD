"""A device cut from a page and pasted on a page numbered in Roman numerals takes a tag of
that page (CR1 for CR102), and its contacts left on the old page follow it at once; with tags
numbered automatically, the count they gave up is taken by the next device of the old page
(the long battery, 0.38, seed 9972, step 1223: relay K6002 cut and pasted on page xix became
K25, its contact on page 6 then K25 too, and page 6 kept K6001, K6003, K6004; the contact
followed only after the step had numbered the pages, still holding count 2)."""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import model as M


class CutPasteCountFreedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.p.settings["tags_auto"] = True
        self.p.settings["report_roman"] = True
        self.s = self.v.sheet()
        self.notes = self.p.make_sheet("Notes")
        self.notes.kind = "report"
        with self.p.edit("add sheet") as ed:
            ed.add_sheet(self.notes)
        self.assertEqual(self.p.sheet_number(self.notes), "i")
        coil = self.win.library.get("symbol", "Relay coil")
        contact = self.win.library.get("symbol", "Contact NO")
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, coil)
            self.ids = [ed.add(self.s, M.Insert(d.name, (4.0, 8.0 - 2 * i), defn=d)).id
                        for i in range(3)]
        mid = self.s.entities[self.ids[1]]
        with self.p.edit("contact") as ed:
            d = M.ensure_block(ed, self.p, contact)
            self.contact = ed.add(self.s, M.Insert(d.name, (12.0, 6.0), defn=d, attrs={
                "TAG": mid.attrs["TAG"], "PARENT": mid.attrs["DEV"]})).id

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def tags(self):
        return [self.s.entities[i].attrs.get("TAG") for i in self.ids if i in self.s.entities]

    def test_count_freed_by_a_cut_pasted_on_a_roman_page_is_taken(self):
        self.assertEqual(self.tags(), ["CR101", "CR102", "CR103"])
        self.assertEqual(self.s.entities[self.contact].attrs.get("TAG"), "CR102")
        self.v.set_selection({self.ids[1]})
        self.assertTrue(self.win.copy_clip(cut=True))
        self.v.run(C.EraseCmd)
        self.v.show_sheet(self.notes.id)
        self.win.paste()
        QTest.keyClick(self.v, Qt.Key_Return)
        self.assertEqual([e.attrs.get("TAG") for e in self.notes.inserts()], ["CR1"])
        self.assertEqual(self.s.entities[self.contact].attrs.get("TAG"), "CR1")
        self.assertEqual(self.tags(), ["CR101", "CR102"])


if __name__ == "__main__":
    unittest.main()
