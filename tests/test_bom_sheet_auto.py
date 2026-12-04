"""Bill of materials sheets kept up to date by themselves, as the table of contents (the owner,
Dec 3 2026: "can the bom update automatically, like the toc?"): a part added, retagged or
erased, or a sheet renumbered, draws them again in the same edit (one Undo puts both back); a
part only moved, or a wire drawn, leaves them as they are."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import report_sheets


class BomSheetAutoTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        d = M.BlockDef("Relay base", "footprint", [M.Polyline([(0, 0), (1, 0), (1, 2)], True)],
                       manufacturer="Allen-Bradley", catalog="700-HN100",
                       description="Relay socket")
        with self.p.edit("x") as ed:
            ed.block(d)
            self.cr1 = ed.add(self.s, M.Insert("Relay base", (3, 3), defn=self.p.blocks[d.name],
                                               attrs={"TAG": "CR1"}))
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "bom")

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def page(self):
        return [s for s in self.p.sheets if s.report == "bom"][0]

    def texts(self):
        return {e.text for e in self.page().entities.values() if hasattr(e, "text")}

    def test_added_retagged_and_erased(self):
        self.assertIn("CR1", self.texts())
        with self.p.edit("add") as ed:
            ed.add(self.s, M.Insert("Relay base", (6, 3), defn=self.p.blocks["Relay base"],
                                    attrs={"TAG": "CR2"}))
        self.assertIn("CR1, CR2", self.texts())
        self.assertFalse(report_sheets.stale(self.p, "bom"))
        self.p.undo()
        self.assertIn("CR1", self.texts())
        self.assertNotIn("CR1, CR2", self.texts())
        e = self.s.entities[self.cr1.id]
        with self.p.edit("retag") as ed:
            ed.change(self.s, e.copy(attrs=dict(e.attrs, TAG="CR7")))
        self.assertIn("CR7", self.texts())
        self.assertNotIn("CR1", self.texts())
        with self.p.edit("erase") as ed:
            ed.remove(self.s, self.cr1.id)
        self.assertNotIn("CR7", self.texts())
        self.assertFalse(report_sheets.stale(self.p, "bom"))

    def test_the_title_block_made_bigger_draws_it_again(self):
        # (the room the title block leaves its table changed: drawn again there, in the same
        # step; the battery, 0.32.3, seed 7101: Save title block left it out of date)
        tb = self.p.title_block
        bb = tb.extents()
        with self.p.edit("Edit title block") as ed:
            ed.add(tb, M.Line((bb[0], bb[3]), (bb[0], bb[3] + 1.5)))
        self.assertFalse(report_sheets.stale(self.p, "bom"))

    def test_a_title_block_strip_put_in_draws_it_again(self):
        # (the strip's room is kept on the sheets after an edit: the table was drawn for the
        # room before it; the battery, 0.32.3, seed 7101)
        from unittest import mock
        from kanzonascad import titleblocks as TBL
        names = [n for n, _b in TBL.names(self.win.library)]
        for part in ("right-hand strip", "bottom strip", "lower right corner"):
            name = next(n for n in names if part in n)
            with mock.patch.object(self.win, "ask_title_block", return_value=name):
                self.win.acts["title_blocks"].trigger()
            self.assertFalse(report_sheets.stale(self.p, "bom"), name)

    def test_an_untagged_block_isnt_listed(self):
        before = self.texts()
        with self.p.edit("add") as ed:
            ed.add(self.s, M.Insert("Relay base", (6, 3), defn=self.p.blocks["Relay base"]))
        self.assertEqual(self.texts(), before)

    def test_a_part_placed_on_its_page_stays(self):
        # (the battery, 0.32.3, seed 8102: a symbol placed on a bill of materials page was
        # erased by the list drawn again for it in the same edit; what is drawn there stays,
        # only the table is drawn again)
        page = self.page()
        with self.p.edit("Insert") as ed:
            e = ed.add(page, M.Insert("Relay base", (15, 2), defn=self.p.blocks["Relay base"],
                                      attrs={"TAG": "CR7"}))
            note = ed.add(page, M.Text((1, 0.5), "SPARES IN STOCK", 0.125))
        self.assertIn(e.id, self.page().entities)
        self.assertIn(note.id, self.page().entities)
        self.assertIn("CR1, CR7", self.texts())
        self.assertFalse(report_sheets.stale(self.p, "bom"))

    def test_moved_or_a_wire_drawn_leaves_it(self):
        ids = set(self.page().entities)
        e = self.s.entities[self.cr1.id]
        with self.p.edit("move") as ed:
            ed.change(self.s, e.moved(2.0, 1.0))
            ed.add(self.s, M.Wire([(0, 0), (1, 0)]))
        self.assertEqual(set(self.page().entities), ids)


    def test_its_own_pages_renumbering_the_sheets_after(self):
        # (the battery, 0.32.3, seed 7101: made after page 1, its pages came in before the
        # page its parts are on, renumbering it; it listed the page's old number)
        two = self.p.make_sheet("Two", "panel")
        with self.p.edit("add") as ed:
            ed.add_sheet(two)
            ed.add(two, M.Insert("Relay base", (3, 3), defn=self.p.blocks["Relay base"],
                                 attrs={"TAG": "CR5"}))
        with self.p.edit("remove") as ed:
            for x in [x for x in self.p.sheets if x.report == "bom"]:
                ed.remove_sheet(x)
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "bom", self.s)
        self.assertEqual(self.p.sheets.index(self.page()), 1)
        self.assertEqual(self.p.sheet_number(two), "3")
        self.assertFalse(report_sheets.stale(self.p, "bom"))
        self.assertIn("1, 3", self.texts())


    def test_footprint_following_its_renumbered_device(self):
        # (the battery, 0.32.3, seed 7101: the bill of materials' pages coming in renumbered
        # the pages after them, their devices' tags followed (CR201 -> CR301), and the
        # footprints placed as those devices took the new tags only after the list was drawn:
        # it listed CR201)
        two = self.p.make_sheet("Two", "panel")
        coil = self.win.library.get("symbol", "Relay coil")
        with self.p.edit("add") as ed:
            ed.add_sheet(two)
            k = M.ensure_block(ed, self.p, coil)
            ed.add(two, M.Insert(k.name, (3, 3), defn=k, attrs={"TAG": "CR201", "DEV": "d1"}))
            ed.add(self.s, M.Insert("Relay base", (6, 3), defn=self.p.blocks["Relay base"],
                                    attrs={"TAG": "CR201", "PARENT": "d1"}))
        with self.p.edit("remove") as ed:
            for x in [x for x in self.p.sheets if x.report == "bom"]:
                ed.remove_sheet(x)
        with self.p.edit("Report sheet") as ed:
            report_sheets.update(ed, self.p, "bom", self.s)
        self.assertEqual(self.p.sheet_number(two), "3")
        self.assertIn("CR1, CR301", self.texts())
        self.assertFalse(report_sheets.stale(self.p, "bom"))

    def test_a_copy_of_its_pieces_on_its_page_stays(self):
        # (the long battery, seed 32305, step 2614: a table line copied with parts, pasted
        # with Enter on a bill of materials page: the parts drew the list again in the same
        # step, which took the pasted line away, on its layer as the list's own are; only
        # what the list drew goes, saved and opened too)
        page = self.page()
        line = next(e for e in page.entities.values() if isinstance(e, M.Line))
        with self.p.edit("Paste") as ed:
            copy = ed.add(page, line.copy(id=None).moved(0.0, -0.5))
            ed.add(self.s, M.Insert("Relay base", (6, 3), defn=self.p.blocks["Relay base"],
                                    attrs={"TAG": "CR2"}))
        self.assertIn("CR1, CR2", self.texts())
        self.assertIn(copy.id, page.entities)
        p2 = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(sorted(next(s for s in p2.sheets if s.report == "bom").report_ids),
                         sorted(page.report_ids))
        with self.p.edit("add") as ed:
            ed.add(self.s, M.Insert("Relay base", (9, 3), defn=self.p.blocks["Relay base"],
                                    attrs={"TAG": "CR3"}))
        self.assertIn("CR1, CR2, CR3", self.texts())
        self.assertIn(copy.id, self.page().entities)
        self.assertEqual(len([e for e in self.page().entities.values()
                              if e.layer == report_sheets.LAYER and e.id not in
                              self.page().report_ids]), 1)


if __name__ == "__main__":
    unittest.main()
