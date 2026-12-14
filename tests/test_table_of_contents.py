"""A table of contents page (the owner, Dec 1 2026): Report sheet's Table of contents, first in
the set with a lowercase Roman page number (counted with Roman panel pages, apart from the
others, so no schematic page renumbers), listing every sheet's page, title and revision, and
kept up to date by itself as sheets change."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M


class TableOfContentsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.win.ask_wire_digits = lambda _project, _pages, _width: False
        self.p = self.v.project
        self.s1 = self.v.sheet()
        with self.p.edit("wire") as ed:
            ed.add(self.s1, M.Wire([(2.0, 5.0), (6.0, 5.0)]))
        for title, kind in (("Two", "schematic"), ("Panel A", "panel")):
            s = self.p.make_sheet(title)
            s.kind = kind
            with self.p.edit("add sheet") as ed:
                ed.add_sheet(s)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def rows(self):
        out = []
        for toc in [s for s in self.p.sheets if s.report == "contents"]:
            by_y = {}
            for e in toc.entities.values():
                if isinstance(e, M.Text) and e.layer == "REPORT":
                    by_y.setdefault(round(e.pos[1], 6), []).append(e)
            for _y, cells in sorted(by_y.items(), key=lambda t: -t[0]):
                out.append([c.text for c in sorted(cells, key=lambda c: c.pos[0])])
        return out

    def pages(self):
        return [(self.p.sheet_number(s), s.title) for s in self.p.sheets]

    def test_made_first_roman_nothing_renumbered(self):
        made = self.win.report_sheet("contents")
        self.assertEqual(len(made), 1)
        self.assertIs(self.p.sheets[0], made[0])
        self.assertEqual(self.pages(), [("i", "Table of Contents"), ("1", "Sheet 1"),
                                        ("2", "Two"), ("3", "Panel A")])
        self.assertEqual([w.num for w in self.s1.wires()], ["101"])
        self.assertEqual(self.rows(), [["Page", "Title", "Revision"],
                                       ["i", "Table of Contents"], ["1", "Sheet 1"],
                                       ["2", "Two"], ["3", "Panel A"]])
        self.p.undo()                                   # (one step)
        self.assertFalse(any(s.report == "contents" for s in self.p.sheets))

    def test_kept_up_to_date_by_itself(self):
        self.win.report_sheet("contents")
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s1, title="Power")
        s = self.p.make_sheet("Three")
        with self.p.edit("New sheet") as ed:
            ed.add_sheet(s)
        with self.p.edit("Move sheet") as ed:
            ed.move_sheet(0, 1)                         # (second in the set)
        self.assertEqual([r[:2] for r in self.rows()[1:]],
                         [["1", "Power"], ["i", "Table of Contents"], ["2", "Two"],
                          ["3", "Panel A"], ["4", "Three"]])
        self.p.undo()
        self.assertEqual(self.rows()[1][:2], ["i", "Table of Contents"])

    def test_with_panel_pages_numbered_apart_one_roman_sequence(self):
        self.win.report_sheet("contents")
        with self.p.edit("Project properties") as ed:
            ed.project_settings({"panel_roman": True})
        self.assertEqual(self.pages(), [("i", "Table of Contents"), ("1", "Sheet 1"),
                                        ("2", "Two"), ("ii", "Panel A")])
        self.assertEqual(self.rows()[-1][:2], ["ii", "Panel A"])

    def test_revision_column(self):
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(self.s1, fields=dict(self.s1.fields, Revision="C"))
        self.win.report_sheet("contents")
        self.assertEqual(self.rows()[2], ["1", "Sheet 1", "C"])

    def test_renamed_it_lists_the_title_it_keeps(self):
        # (the battery, seed 91214: renamed, it listed the new title and then put its own back)
        made = self.win.report_sheet("contents")
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(made[0], title="Drawing index")
        self.assertEqual(self.rows()[1][:2], ["i", made[0].title])

    def test_what_is_drawn_on_it_stays(self):
        # (the battery, seed 91214: a selector switch placed on it went at the next change)
        made = self.win.report_sheet("contents")
        with self.p.edit("note") as ed:
            note = ed.add(made[0], M.Text((1.0, 1.0), "Issued for review", 0.1))
        s = self.p.make_sheet("Three")
        with self.p.edit("New sheet") as ed:
            ed.add_sheet(s)
        self.assertIn(note.id, made[0].entities)
        self.assertEqual(self.rows()[-1][:2], ["4", "Three"])

    def test_not_redrawn_for_nothing(self):
        # (the battery, seed 91218: any settings kept, an array's, drew it anew, new objects)
        made = self.win.report_sheet("contents")
        ids = set(made[0].entities)
        with self.p.edit("Array") as ed:
            ed.project_settings({"text_height": 0.15})
        self.assertEqual(set(made[0].entities), ids)

    def test_still_roman_when_its_kind_is_changed(self):
        # (the battery, seed 91218: made a schematic sheet in Sheet properties, it was page 2)
        made = self.win.report_sheet("contents")
        with self.p.edit("Sheet properties") as ed:
            ed.sheet_meta(made[0], kind="schematic")
        self.assertEqual(self.p.sheet_number(made[0]), "i")

    def test_redrawn_when_its_page_changes_size(self):
        # (the battery, seed 91218: its page's scale changed left its table past the border)
        made = self.win.report_sheet("contents")
        before = sorted(e.bbox() for e in made[0].entities.values() if e.layer == "REPORT")
        with self.p.edit("Sheet scale") as ed:
            ed.sheet_scale(made[0], 0.5)
        after = sorted(e.bbox() for e in made[0].entities.values() if e.layer == "REPORT")
        self.assertNotEqual(before, after)

    def listed_pages(self):
        """The page numbers the table of contents lists, page by page, column by column (its
        rows run in columns side by side, 0.37.18: each column under a "Page" header of its
        own, the page number under it)."""
        out = []
        for toc in [s for s in self.p.sheets if s.report == "contents"]:
            texts = [e for e in toc.entities.values()
                     if isinstance(e, M.Text) and e.layer == "REPORT"]
            heads = sorted(t.pos[0] for t in texts if t.text == "Page")
            for x in heads:
                out += [t.text for t in sorted(texts, key=lambda t: -t.pos[1])
                        if abs(t.pos[0] - x) < 1e-6 and t.text != "Page"]
        return out

    def test_many_sheets_take_more_pages(self):
        # (more than a page holds in its columns: 70 fit on one ANSI B page in two, 0.37.18)
        for i in range(300):
            s = self.p.make_sheet("Extra %d" % i)
            with self.p.edit("add") as ed:
                ed.add_sheet(s)
        made = self.win.report_sheet("contents")
        self.assertGreater(len(made), 1)
        self.assertEqual([self.p.sheet_number(s) for s in made],
                         ["i", "ii", "iii", "iv", "v"][:len(made)])
        self.assertEqual(self.listed_pages(), [self.p.sheet_number(s) for s in self.p.sheets])


if __name__ == "__main__":
    unittest.main()
