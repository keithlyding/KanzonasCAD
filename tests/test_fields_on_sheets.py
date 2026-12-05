"""Fields in braces in a sheet's texts and multi-line notes (the owner, Dec 3 2026, a title page
showing {Project}: "Can fields be used outside of the title block?"; texts and notes only, not
block attributes): drawn, printed and exported with the field's value, kept in the text as
typed (editing it shows the braces), drawn again when the value changes; a name that isn't a
field stays as typed."""
import os
import tempfile
import unittest

from PySide6.QtGui import QImage, QPainter

from tests.util import APP, window

from kanzonascad import fileio
from kanzonascad import model as M
from kanzonascad import sheetframe as SF


def drawn_texts(ren):
    """Every string the renderer draws on its sheet (not the title block)."""
    img = QImage(200, 100, QImage.Format_ARGB32)
    p = QPainter(img)
    ren.paint(p)
    p.end()
    return {it[1] for ch in ren.chunks.values() for items in ch.texts.values() for it in items}


class FieldsOnSheetsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        fields = dict(self.p.fields)
        fields.update({"Project": "Full Pallet Conveyance", "Project number": "C202551255"})
        with self.p.edit("Project properties") as ed:
            ed.project_fields(fields)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def add(self, e):
        with self.p.edit("text") as ed:
            return self.s.entities[ed.add(self.s, e).id]

    def test_text_and_note_drawn_filled_kept_as_typed(self):
        t = self.add(M.Text((8, 6), "{Project}", 0.5, align="center"))
        n = self.add(M.MText((2, 9), "JOB {Project number}\nSHEET {Sheet} OF {Sheets}", 0.2))
        got = drawn_texts(self.v.renderer())
        self.assertIn("Full Pallet Conveyance", got)
        self.assertIn("JOB C202551255", got)
        self.assertIn("SHEET 1 OF %d" % len(self.p.sheets), got)
        self.assertNotIn("{Project}", got)
        # (the text itself keeps its braces: what editing it shows, and what is saved)
        self.assertEqual(self.s.entities[t.id].text, "{Project}")
        self.assertTrue(self.s.entities[n.id].text.startswith("JOB {Project number}"))

    def test_capitals_as_typed_or_not(self):
        # (the owner's title page: {Project Number} for the field Project number)
        self.add(M.Text((8, 5), "{Project Number}", 0.3))
        self.assertIn("C202551255", drawn_texts(self.v.renderer()))

    def test_not_a_field_stays_as_typed(self):
        self.add(M.Text((8, 4), "{Projet}", 0.3))
        self.add(M.MText((1, 1), "{\\fArial;BOLD} NOTE", 0.2))     # (a DXF note's codes)
        got = drawn_texts(self.v.renderer())
        self.assertIn("{Projet}", got)
        self.assertNotIn("Projet", self.p.fields)                 # (no field made of it)

    def test_drawn_again_when_the_value_changes_and_undone(self):
        self.add(M.Text((8, 6), "{Project}", 0.5))
        ren = self.v.renderer()
        self.assertIn("Full Pallet Conveyance", drawn_texts(ren))
        fields = dict(self.p.fields)
        fields["Project"] = "Case Packer"
        with self.p.edit("Project properties") as ed:
            ed.project_fields(fields)
        got = drawn_texts(ren)
        self.assertIn("Case Packer", got)
        self.assertNotIn("Full Pallet Conveyance", got)
        self.p.undo()
        self.assertIn("Full Pallet Conveyance", drawn_texts(ren))

    def test_page_number_follows_the_sheets(self):
        self.add(M.Text((8, 6), "PAGE {Sheet}", 0.5))
        ren = self.v.renderer()
        self.assertIn("PAGE 1", drawn_texts(ren))
        new = self.p.make_sheet("Before")
        with self.p.edit("add sheet") as ed:
            ed.add_sheet(new, 0)
        self.assertIn("PAGE 2", drawn_texts(ren))

    def test_block_attributes_not_filled(self):
        d = M.BlockDef("Box", "symbol", [M.Line((0, 0), (1, 0))])
        with self.p.edit("block") as ed:
            ed.block(d)
            ed.add(self.s, M.Insert("Box", (3, 3), defn=self.p.blocks["Box"],
                                    attrs={"DESC": "{Project}"}))
        self.assertFalse(SF.has_fields(list(self.s.inserts())[0]))

    def test_picked_and_window_selected_by_what_it_shows(self):
        # ({Project} typed is short; "Full Pallet Conveyance" reaches far past it: a click on
        # its end picks it, a window round what shows selects it)
        t = self.add(M.Text((2, 6), "{Project}", 0.5))
        self.v.renderer()._refresh()
        shown = self.v.renderer().shown(t)
        bb = shown.bbox()
        self.assertGreater(bb[2], t.bbox()[2] + 1.0)
        end = (bb[2] - 0.1, (bb[1] + bb[3]) / 2)
        got = self.v.pick_entity(end)
        self.assertIsNotNone(got)
        self.assertEqual(got.id, t.id)
        self.assertIs(got, self.s.entities[t.id])                 # (the text, not the copy)
        self.v._window = {"start": (bb[0] - 0.2, bb[1] - 0.2), "lasso": None}
        self.assertIn(t.id, self.v._window_ids((bb[2] + 0.2, bb[3] + 0.2)))
        self.v._window = None

    def test_shorter_than_typed_not_caught_past_what_it_shows(self):
        # ({Sheets} shows "1": a crossing or a click that reaches only the braces typed past
        # it catches nothing; the sweep, 0.33, seed 7210)
        t = self.add(M.Text((2, 6), "{Sheets}", 0.5))
        self.v.renderer()._refresh()
        shown = self.v.renderer().shown(t).bbox()
        typed = t.bbox()
        self.assertLess(shown[2] + 0.5, typed[2])
        x = (shown[2] + typed[2]) / 2
        self.v._window = {"start": (typed[2] + 1.0, shown[1] - 1.0), "lasso": None}
        self.assertNotIn(t.id, self.v._window_ids((x, shown[3] + 1.0)))     # (a crossing)
        self.v._window = None
        self.assertIsNone(self.v.pick_entity((x, (shown[1] + shown[3]) / 2)))
        self.v._window = {"start": (typed[2] + 1.0, shown[1] - 1.0), "lasso": None}
        self.assertIn(t.id, self.v._window_ids((shown[2] - 0.05, shown[3] + 1.0)))
        self.v._window = None

    def test_dxf_carries_the_values(self):
        import ezdxf
        self.add(M.Text((8, 6), "{Project}", 0.5))
        self.add(M.MText((2, 9), "JOB {Project number}", 0.2))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out.dxf")
            fileio.export_dxf(self.p, self.s, path)
            msp = ezdxf.readfile(path).modelspace()
            texts = [e.dxf.text for e in msp.query("TEXT")] + \
                [e.text for e in msp.query("MTEXT")]
            self.assertIn("Full Pallet Conveyance", texts)
            self.assertTrue(any("C202551255" in t for t in texts), texts)
            self.assertFalse(any("{Project" in t for t in texts), texts)

    def test_title_block_sheet_keeps_its_braces(self):
        # (the title block's own texts are filled on each sheet, not on its own sheet)
        tb = self.p.title_block
        with self.p.edit("tb") as ed:
            ed.add(tb, M.Text((1, 1), "{Project}", 0.2))
        from kanzonascad.render import SheetRenderer
        self.assertIn("{Project}", drawn_texts(SheetRenderer(self.p, tb)))


if __name__ == "__main__":
    unittest.main()
