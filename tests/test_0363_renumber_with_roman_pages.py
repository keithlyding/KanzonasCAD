"""Update numbers, renumbering several sheets in one step, gives a page numbered in Roman
numerals (its tags CR1, CR2...: no page in them) the lowest counts free once the step is done:
a tag still on another sheet renumbered in the same step doesn't hold its count (the battery,
0.36.3, seed 36303: X4 and X5 left on page 17 from before it was numbered 17, renumbered
X1701, X1702 in the same step, made the Roman page's next device X8, not X4)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M


class RenumberRomanTest(unittest.TestCase):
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
        d = self.win.library.get("symbol", "Relay coil")
        with self.p.edit("coils") as ed:
            # (page 2's coils tagged as on a page with no number: CR1, CR2, not locked)
            for i, (s, tag) in enumerate(((self.s2, "CR1"), (self.s2, "CR2"),
                                          (self.pn, "CR7"), (self.pn, "CR9"))):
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

    def test_the_lowest_counts_free_after_the_step(self):
        o = {"tags": True, "wires": False, "xrefs": False, "renumber": True,
             "sheets": list(self.p.sheets)}
        self.win.ask_update_numbers = lambda project, sheet: o
        try:
            self.win.update_numbers()
        finally:
            self.win.__dict__.pop("ask_update_numbers", None)
        self.assertEqual(self.tags_on(self.s2), ["CR201", "CR202"])
        self.assertEqual(self.tags_on(self.pn), ["CR1", "CR2"])

    def test_two_roman_pages_never_share_a_tag(self):
        # (a second panel page, ii: a page renumbered before another keeps its new tags, and
        # they count for the next: the same seed, two Q7)
        pn2 = self.add("panel", "Panel B")
        d = self.win.library.get("symbol", "Relay coil")
        with self.p.edit("coil") as ed:
            ed.add(pn2, M.Insert(d.name, (2.0, 5.0), 0.0, 1.0, False, {"TAG": "CR5"}, d, 0.1))
        self.assertEqual([self.p.sheet_number(s) for s in self.p.sheets], ["1", "i", "2", "ii"])
        o = {"tags": True, "wires": False, "xrefs": False, "renumber": True,
             "sheets": list(self.p.sheets)}
        self.win.ask_update_numbers = lambda project, sheet: o
        try:
            self.win.update_numbers()
        finally:
            self.win.__dict__.pop("ask_update_numbers", None)
        got = self.tags_on(self.pn) + self.tags_on(pn2)
        self.assertEqual(sorted(got), ["CR1", "CR2", "CR3"])

    def test_one_sheet_alone_still_keeps_clear_of_the_others(self):
        o = {"tags": True, "wires": False, "xrefs": False, "renumber": True,
             "sheets": [self.pn]}
        self.win.ask_update_numbers = lambda project, sheet: o
        try:
            self.win.update_numbers()
        finally:
            self.win.__dict__.pop("ask_update_numbers", None)
        self.assertEqual(self.tags_on(self.s2), ["CR1", "CR2"])
        self.assertEqual(self.tags_on(self.pn), ["CR3", "CR4"])


if __name__ == "__main__":
    unittest.main()
