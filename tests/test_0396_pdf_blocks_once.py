"""Smaller PDFs: each block's lines written once (the owner, Dec 14 2026: the 32-sheet
project's PDF was 5.2 MB, 4.4 MB of it the panel's footprints written copy by copy). Export to
PDF writes a block's lines once as a form and places it per copy (pdf_forms), when that makes
the file smaller; the pages draw as before, with the same texts and links."""
import os
import random
import tempfile
import unittest
from unittest import mock

from tests import battery_checks as BC
from tests.util import APP, window

from kanzonascad import fileio, pdf_forms
from kanzonascad import model as M

STAMP = "kanzonascad.sheetframe.stamp_now"     # (the time printed: the same in both)


def lines_block(name, n, seed):
    rnd = random.Random(seed)
    ents = []
    for _i in range(n):
        x, y = rnd.uniform(0, 2), rnd.uniform(0, 4)
        ents.append(M.Line((x, y), (x + rnd.uniform(-.2, .2), y + rnd.uniform(-.2, .2))))
    return M.BlockDef(name, entities=ents, kind="footprint")


def forms_in(path):
    from pypdf import PdfReader
    got = set()
    for pg in PdfReader(path).pages:
        for _k, ref in (pg["/Resources"].get("/XObject") or {}).items():
            if ref.get_object().get("/Subtype") == "/Form":
                got.add(ref.idnum)
    return got


class BlocksOnceTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.dir = tempfile.mkdtemp()
        self.panel = self.p.make_sheet("Panel")
        self.panel.kind = "panel"
        with self.p.edit("panel") as ed:
            ed.add_sheet(self.panel)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def both(self, **kw):
        old = os.path.join(self.dir, "old.pdf")
        new = os.path.join(self.dir, "new.pdf")
        with mock.patch(STAMP, lambda: "12/18/2026 3:14 PM"):
            with mock.patch.object(pdf_forms, "available", lambda: False):
                fileio.export_pdf(self.p, old, **kw)
            fileio.export_pdf(self.p, new, **kw)
        return old, new

    def alike(self, old, new):
        a, b = BC.pdf_pages(old), BC.pdf_pages(new)
        self.assertEqual(len(a), len(b))
        for x, y in zip(a, b):
            self.assertEqual(BC.ink_apart(x, y), 0)
        self.assertEqual(BC.pdf_texts(old), BC.pdf_texts(new))

    def test_owner_panel_a_fifth_the_size(self):
        # (as the owner's panel: 115 terminal blocks of 369 pieces, 22 drives of 636, two
        # I/O modules of 3,806)
        with self.p.edit("footprints") as ed:
            for k, (name, n, copies) in enumerate((("TB", 369, 115), ("VFD", 636, 22),
                                                   ("IO", 3806, 2))):
                ed.block(lines_block(name, n, k))
                d = self.p.blocks[name]
                for i in range(copies):
                    ed.add(self.panel, M.Insert(name, (1 + (i % 40) * 0.6,
                                                       1 + (i // 40) * 5 + 15 * k), defn=d))
        old, new = self.both(sheets=[self.panel])
        self.assertLess(os.path.getsize(new) * 4, os.path.getsize(old),
                        (os.path.getsize(old), os.path.getsize(new)))
        self.assertEqual(len(forms_in(new)), 3)         # (each written once)
        self.alike(old, new)

    def test_turned_mirrored_scaled_in_a_detail_view(self):
        d = M.BlockDef("Mixed", kind="footprint", entities=[
            M.Line((0, 0), (1.5, 0.2)), M.Polyline([(0, 0), (0, 1), (0.6, 1.4)], closed=True),
            M.Circle((0.7, 0.5), 0.3), M.Arc((1.2, 1.0), 0.25, 30.0, 250.0),
            M.Text((0.2, -0.3), "FP", 0.1)])
        with self.p.edit("footprints") as ed:
            ed.block(d)
            d = self.p.blocks["Mixed"]
            for i, (ang, mir, sc) in enumerate(((0, False, 1.0), (33, False, 1.0),
                                                (90, True, 1.0), (270, False, 0.5),
                                                (180, True, 2.0), (12, True, 0.5))):
                ed.add(self.panel, M.Insert("Mixed", (2 + 3 * i, 4), angle=ang, mirror=mir,
                                            scale=sc, defn=d))
            ed.add(self.panel, M.Callout("rect", (1, 2, 9, 7), "A", 1,
                                         height=0.1 * self.panel.k()))
            ed.add(self.p.sheets[0], M.Detail("rect", (1, 2, 9, 7), (8, 6), 1.5, "A", 1,
                                              height=0.1 * self.p.sheets[0].k()))
        for mono in (True, False):
            with mock.patch.object(pdf_forms, "worth", lambda pieces, copies: True):
                old, new = self.both(mono=mono)
            self.assertTrue(forms_in(new))
            self.alike(old, new)

    def test_worth_it_only(self):
        # (a small block used twice: its form would cost more than its lines)
        self.assertFalse(pdf_forms.worth(13, 2))
        self.assertFalse(pdf_forms.worth(3806, 1))
        self.assertTrue(pdf_forms.worth(369, 115))
        self.assertTrue(pdf_forms.worth(3806, 2))

    def test_left_as_they_are(self):
        shapes = [M.Line((0, i * 0.1), (1, i * 0.1)) for i in range(40)]
        blocks = [M.BlockDef("Dashed", kind="footprint",
                             entities=shapes + [M.Line((0, 5), (1, 5), dash=0.1)]),
                  M.BlockDef("Colors", kind="footprint", entities=list(shapes),
                             own_colors=True),
                  M.BlockDef("Hatched", kind="footprint", entities=shapes + [
                      M.Hatch([[(0, 0), (1, 0), (1, 1)]], "SOLID")]),
                  M.BlockDef("Plain", kind="footprint", entities=list(shapes))]
        with self.p.edit("footprints") as ed:
            for d in blocks:
                ed.block(d)
                for i in range(5):
                    ed.add(self.panel, M.Insert(d.name, (2 * i, 3), defn=self.p.blocks[d.name]))
        forms = pdf_forms.Forms(self.p)
        taken = {e.block for e in self.panel.inserts() if forms.takes(e)}
        self.assertEqual(taken, {"Plain"})

    def test_without_pypdf_drawn_copy_by_copy(self):
        with self.p.edit("footprints") as ed:
            ed.block(lines_block("TB", 200, 1))
            for i in range(10):
                ed.add(self.panel, M.Insert("TB", (i, 3), defn=self.p.blocks["TB"]))
        old, new = self.both(sheets=[self.panel])
        self.assertFalse(forms_in(old))
        self.assertEqual(len(forms_in(new)), 1)


if __name__ == "__main__":
    unittest.main()
