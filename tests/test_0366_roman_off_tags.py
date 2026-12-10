"""A page numbered in Roman numerals that becomes a numbered page (Page numbers i, ii, iii...
turned off for its kind in Project properties, or for the sheet in Sheet properties): its
devices' tags, CR7 (a count with no page, as numbering gives on a Roman page), follow the
page, CR207, as the manual says ("Turning it on or off renumbers the pages it changes, and
their unlocked wire numbers and tags follow"); a tag with no page typed on a page that was
already numbered stays as typed (the battery, 0.36.6, seed 36604, step 802: Q43, given on a
Roman panel page, was left on page 4 when panel pages went back to digits)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M


class RomanOffTagsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s1 = self.v.sheet()
        self.pn = self.add("panel", "Panel A")
        self.s2 = self.add("schematic", "Two")
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"panel_roman": True})
        self.assertEqual([self.p.sheet_number(s) for s in self.p.sheets], ["1", "i", "2"])
        coil = self.win.library.get("symbol", "Relay coil")
        with self.p.edit("coils") as ed:
            d = M.ensure_block(ed, self.p, coil)
            for i, (s, tag) in enumerate(((self.pn, "CR7"), (self.pn, "CR9"),
                                          (self.s2, "CR5"))):
                ed.add(s, M.Insert(d.name, (2.0 + 2 * i, 5.0), 0.0, 1.0, False,
                                   {"TAG": tag}, d, 0.1))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def add(self, kind, title):
        s = self.p.make_sheet(title)
        s.kind = kind
        with self.p.edit("add sheet") as ed:
            ed.add_sheet(s)
        return s

    def tags_on(self, s):
        return sorted(e.attrs.get("TAG") for e in s.inserts())

    def test_turned_off_for_its_kind(self):
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"panel_roman": False})
        self.assertEqual([self.p.sheet_number(s) for s in self.p.sheets], ["1", "2", "3"])
        self.assertEqual(self.tags_on(self.pn), ["CR207", "CR209"])
        # (typed with no page on a page already numbered: as typed)
        self.assertEqual(self.tags_on(self.s2), ["CR5"])
        self.p.undo()
        self.assertEqual(self.tags_on(self.pn), ["CR7", "CR9"])
        self.p.redo()
        self.assertEqual(self.tags_on(self.pn), ["CR207", "CR209"])
        # (and on again: back to counts with no page)
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"panel_roman": True})
        self.assertEqual(self.tags_on(self.pn), ["CR7", "CR9"])

    def test_turned_off_for_the_sheet(self):
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.pn, roman=False)
        self.assertEqual(self.p.sheet_number(self.pn), "2")
        self.assertEqual(self.tags_on(self.pn), ["CR207", "CR209"])
        self.assertEqual(self.tags_on(self.s2), ["CR5"])

    def test_a_sheet_numbered_all_along_keeps_a_typed_tag(self):
        # (a sheet moved, its page changed, no Roman page involved: CR5 stays)
        with self.p.edit("move") as ed:
            ed.move_sheet(self.p.sheets.index(self.s2), 0)
        self.assertEqual(self.p.sheet_number(self.s2), "1")
        self.assertEqual(self.tags_on(self.s2), ["CR5"])


if __name__ == "__main__":
    unittest.main()
