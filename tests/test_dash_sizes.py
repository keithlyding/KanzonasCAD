"""A dashed box's or polygon's text height and line thickness (the owner, Dec 8 2026: "I need
to be able to edit the size of the text for dashed boxes and dashed polylines", and "I also
need to be able to edit the thickness of the dashed lines both poly and rectangle").

The Properties panel's Text height (on paper) sets its note's and tag's height, its dashes
keeping their length; Line thickness (on paper) draws its dashes that thick on the screen, on
paper and in a PDF, and a DXF gets it as their lineweight; blank, the thin line. Both are on
paper: a 1:4 sheet keeps them four times larger, and a sheet's scale changed keeps them."""
import os
import tempfile
import unittest

from PySide6.QtGui import QColor, QImage, QPainter

from tests.util import APP, window

from kanzonascad import fileio
from kanzonascad import model as M
from kanzonascad import props_panel
from kanzonascad import render


def box(**kw):
    kw.setdefault("height", 0.1)
    return M.DashBox.from_corners((0.5, 3.5), (3.5, 0.5), text="MCC-1\nBucket 3", **kw)


class Model(unittest.TestCase):
    def test_kept_and_drawn(self):
        b = box(text_h=0.25, weight=0.02)
        b2 = M.Entity.from_dict(b.to_dict())
        self.assertEqual((b2.text_h, b2.weight), (0.25, 0.02))
        self.assertEqual({t.height for t in b2.parts() if isinstance(t, M.Text)}, {0.25})
        # (its dashes as they were: they go by its height)
        self.assertEqual(b2.dash_pieces(), box().dash_pieces())
        plain = box()
        self.assertEqual((plain.text_h, plain.weight, plain.note_height()), (None, 0.0, 0.1))
        self.assertNotIn("text_h", plain.to_dict())
        self.assertNotIn("weight", plain.to_dict())
        self.assertEqual((box(text_h=-1, weight=float("nan")).text_h,
                          box(weight=float("nan")).weight), (None, 0.0))

    def test_a_polygon_too_and_the_sheets_scale(self):
        pg = M.DashPolygon([(0, 0), (2, 0), (1, 2)], text="A", height=0.1, text_h=0.2,
                           weight=0.01)
        self.assertEqual({t.height for t in pg.parts() if isinstance(t, M.Text)}, {0.2})
        big = M.paper_scaled(pg, 4.0)
        self.assertEqual((big.height, big.text_h, big.weight), (0.4, 0.8, 0.04))
        self.assertIsNone(M.paper_scaled(box(), 4.0).text_h)

    def test_dxf_lineweight(self):
        self.assertEqual(fileio.dxf_lineweight(0.02), 50)       # (0.508 mm)
        self.assertEqual(fileio.dxf_lineweight(0.0001), 5)


class Window(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("boxes") as ed:
            ed.sheet_scale(self.s, 0.25)                  # (1:4: four drawing inches a paper's)
            self.a = ed.add(self.s, box(height=0.4))
            self.b = ed.add(self.s, M.DashPolygon([(5, 0), (9, 0), (7, 4)], text="B",
                                                  height=0.4))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def now(self, e):
        return self.s.entities[e.id]

    def test_the_properties_panel(self):
        ents = [self.now(self.a), self.now(self.b)]
        groups = dict(props_panel.fields_for(self.win, self.p, self.s, ents))
        by_key = {f.key: (f, v) for f, v, _x in groups["Dashed boxes"]}
        self.assertEqual(by_key["dash_text_h"][1], 0.1)
        self.assertIsNone(by_key["dash_weight"][1])
        self.v.set_selection({self.a.id, self.b.id})
        self.win.props_fill()
        steps = len(self.p.undo_stack)
        self.win.props_apply(by_key["dash_text_h"][0], 0.2)
        self.win.props_apply(by_key["dash_weight"][0], 0.02)
        self.assertEqual(len(self.p.undo_stack), steps + 2)
        for e in (self.a, self.b):
            e = self.now(e)
            self.assertAlmostEqual(e.text_h, 0.8)
            self.assertAlmostEqual(e.weight, 0.08)
            self.assertEqual(e.height, 0.4)             # (its dashes as they were)
        # (blank: the thin line again)
        self.win.props_apply(by_key["dash_weight"][0], None)
        self.assertEqual(self.now(self.a).weight, 0.0)
        self.p.undo()
        self.assertAlmostEqual(self.now(self.a).weight, 0.08)
        # (one box alone: its own group's name)
        groups = dict(props_panel.fields_for(self.win, self.p, self.s, [self.now(self.a)]))
        self.assertIn("Dashed box", groups)

    def ink(self, weight):
        with self.p.edit("weight") as ed:
            ed.change(self.s, self.now(self.a).copy(weight=weight, text=""))
            ed.remove(self.s, self.b.id)
        img = QImage(400, 400, QImage.Format_ARGB32)
        img.fill(QColor("white"))
        pt = QPainter(img)
        pt.translate(0, 400)
        pt.scale(100, -100)
        render.SheetRenderer(self.p, self.s, mono=True).paint(pt, pen_width=0.0, paper=False)
        pt.end()
        self.p.undo()
        return sum(1 for y in range(0, 400, 2) for x in range(0, 400, 2)
                   if QColor(img.pixel(x, y)).lightness() < 128)

    def test_drawn_thick(self):
        thin, thick = self.ink(0.0), self.ink(0.2)          # (0.05" on paper: 5 pixels)
        self.assertGreater(thin, 0)
        self.assertGreater(thick, 3 * thin)

    def test_dxf(self):
        import ezdxf
        with self.p.edit("weight") as ed:
            ed.change(self.s, self.now(self.a).copy(weight=0.08))
        path = os.path.join(tempfile.mkdtemp(), "box.dxf")
        fileio.export_dxf(self.p, self.s, path, include_frame=False)
        lines = [e for e in ezdxf.readfile(path).modelspace() if e.dxftype() == "LINE"]
        got = sorted({e.dxf.lineweight for e in lines})
        self.assertIn(50, got)                  # (the box's: 0.02" is 0.508 mm)
        self.assertEqual(len([e for e in lines if e.dxf.lineweight == 50]),
                         len(self.now(self.a).dash_pieces()))


if __name__ == "__main__":
    unittest.main()
