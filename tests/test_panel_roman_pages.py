"""Panel pages numbered apart (the owner, Dec 1 2026): with the project's panel_roman setting
(Project properties, Panel), panel sheets are i, ii, iii... and the other sheets 1, 2, 3...
counting only themselves, so a panel page added never shifts a schematic page's number, its
wire numbers or its tags; grid references, title blocks and reports show the Roman page."""
import os
import tempfile
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M
from kanzonascad import sheetframe
from kanzonascad import tags
from kanzonascad import wirenums


class RomanTest(unittest.TestCase):
    def test_roman(self):
        self.assertEqual([M.roman(n) for n in (1, 2, 3, 4, 5, 9, 14, 40, 1994)],
                         ["i", "ii", "iii", "iv", "v", "ix", "xiv", "xl", "mcmxciv"])

    def test_numbers_read_back(self):
        self.assertEqual(wirenums.split("ii01", 2), ("ii", 1, ""))
        self.assertEqual(wirenums.split("1001", 2), ("10", 1, ""))
        self.assertEqual(tags.split("CRii01", "CR", 2), ("ii", 1))
        self.assertEqual(tags.split("CR601", "CR", 2), ("6", 1))


class PanelPagesTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.s1 = self.v.sheet()
        self.pn = self.add("panel", "Panel A")
        self.s2 = self.add("schematic", "Two")
        for s in (self.s1, self.pn, self.s2):
            self.circuit(s)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def add(self, kind, title, at=None):
        s = self.p.make_sheet(title)
        s.kind = kind
        with self.p.edit("add sheet") as ed:
            ed.add_sheet(s, at) if at is not None else ed.add_sheet(s)
        return s

    def circuit(self, s):
        self.v.show_sheet(s.id)
        with self.p.edit("wire") as ed:
            ed.add(s, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
        self.v.run(C.InsertCmd, self.win.library.get("symbol", "Relay coil"), {})
        type_in(self.v, "8,5")
        while self.v.cmd is not None:
            self.v.cmd.enter()

    def pages(self):
        return [self.p.sheet_number(s) for s in self.p.sheets]

    def numbers(self, s):
        return ([w.num for w in s.wires()], [e.attrs.get("TAG") for e in s.inserts()])

    def roman_on(self, on=True):
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"panel_roman": on})

    def test_off_every_sheet_by_its_place(self):
        self.assertEqual(self.pages(), ["1", "2", "3"])
        self.assertEqual(self.numbers(self.s2), (["301"], ["CR301"]))

    def test_on_panel_pages_apart_and_numbers_follow(self):
        self.roman_on()
        self.assertEqual(self.pages(), ["1", "i", "2"])
        self.assertEqual(self.numbers(self.s2), (["201"], ["CR201"]))
        self.assertEqual(self.numbers(self.pn), (["i01"], ["CR1"]))
        self.p.undo()                                   # (one step: all back)
        self.assertEqual(self.pages(), ["1", "2", "3"])
        self.assertEqual(self.numbers(self.s2), (["301"], ["CR301"]))

    def test_a_panel_page_added_shifts_no_schematic_page(self):
        self.roman_on()
        before = (self.numbers(self.s1), self.numbers(self.s2))
        self.add("panel", "Panel B", at=0)
        self.assertEqual(self.pages(), ["i", "1", "ii", "2"])
        self.assertEqual((self.numbers(self.s1), self.numbers(self.s2)), before)
        self.assertEqual(self.numbers(self.pn), (["ii01"], ["CR1"]))

    def test_tags_on_roman_pages_count_across_the_project(self):
        # (0.36.1, the owner, Dec 10 2026: "No tag should ever be tagged with Roman numerals":
        # CR1, CR2... on every Roman page, never a page's CR101)
        self.roman_on()
        pb = self.add("panel", "Panel B")
        self.circuit(pb)
        self.assertEqual(self.pages(), ["1", "i", "2", "ii"])
        self.assertEqual([self.numbers(s)[1] for s in (self.s1, self.pn, self.s2, pb)],
                         [["CR101"], ["CR1"], ["CR201"], ["CR2"]])
        self.assertEqual(tags.split("CR2", "CR", 2), ("", 2))
        self.assertIsNone(tags.split("CR02", "CR", 2))
        self.assertEqual(tags.split("CR201", "CR", 2), ("2", 1))

    def test_an_old_roman_tag_is_renumbered_without_its_page(self):
        self.roman_on()
        e = next(iter(self.pn.inserts()))
        with self.p.edit("old tag") as ed:
            ed.change(self.pn, e.copy(attrs=dict(e.attrs, TAG="CRII01")))
        self.v.show_sheet(self.pn.id)
        with self.p.edit("Renumber sheet") as ed:
            tags.renumber_sheet(ed, self.p, self.pn)
        self.assertEqual(self.numbers(self.pn)[1], ["CR1"])
        with self.p.edit("old tag") as ed:
            ed.change(self.pn, self.pn.entities[e.id].copy(attrs=dict(e.attrs, TAG="CRII01")))
        with self.p.edit("Update numbers") as ed:
            tags.fix_sheet(ed, self.p, self.pn)
        self.assertEqual(self.numbers(self.pn)[1], ["CR1"])

    def test_grid_references_and_title_block(self):
        self.roman_on()
        self.add("panel", "Panel B")
        self.assertTrue(self.p.zone_text(self.pn, 3.0, 5.0).startswith("i-"))
        self.assertTrue(self.p.zone_text(self.s2, 3.0, 5.0).startswith("2-"))
        # ({Sheets} counts every sheet; {Last sheet} gives the last page's number: 0.31.8)
        f = sheetframe.field_values(self.p, self.pn)
        self.assertEqual((f["Sheet"], f["Sheets"], f["Last sheet"]), ("i", "4", "ii"))
        f = sheetframe.field_values(self.p, self.s2)
        self.assertEqual((f["Sheet"], f["Sheets"]), ("2", "4"))

    def test_own_number_kept(self):
        with self.p.edit("number") as ed:
            ed.sheet_meta(self.pn, number="P1")
        self.roman_on()
        self.assertEqual(self.p.sheet_number(self.pn), "P1")

    def test_saved_and_opened(self):
        self.roman_on()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "roman.kzcad")
            self.p.save(path, backups=0)
            q = M.Project.load(path)
        self.assertEqual([q.sheet_number(s) for s in q.sheets], ["1", "i", "2"])


if __name__ == "__main__":
    unittest.main()
