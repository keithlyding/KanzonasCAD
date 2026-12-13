"""A detail view is drawn again only when what it shows changed: a line added elsewhere on its
callout's sheet keeps every other detail's drawing (1,000 details on a sheet were all drawn
again for one line, the build's "speed budget (detail views)", 0.37.10), and a line added in
its window, a layer changed or the change undone shows at once, painted by the same renderer
as the screen's keeps it."""
import unittest

from PySide6.QtGui import QColor, QImage, QPainter

from kanzonascad import model as M
from kanzonascad import render as R
from tests import test_033_detail_views as base


def ink(renderer, sheet, x, y):
    """Is anything drawn at (x, y) inches, painted by this renderer (kept between paints)?"""
    w, h = sheet.paper()
    img = QImage(int(w * 50), int(h * 50), QImage.Format_ARGB32)
    img.fill(QColor("white"))
    qp = QPainter(img)
    qp.translate(0, h * 50)
    qp.scale(50 * sheet.scale, -50 * sheet.scale)
    renderer.paint(qp, pen_width=0.02 * sheet.k())
    qp.end()
    c = img.pixelColor(int(x * 50), int(h * 50 - y * 50))
    return c.red() < 200 or c.green() < 200 or c.blue() < 200


class DetailRedrawTest(unittest.TestCase):
    setUp, tearDown, make = (base.DetailViewTest.setUp, base.DetailViewTest.tearDown,
                             base.DetailViewTest.make)

    def test_drawn_again_only_when_what_it_shows_changed(self):
        (cs, c), (ds, d) = self.make()
        r = R.SheetRenderer(self.p, self.s2)
        self.assertFalse(ink(r, self.s2, 7.0, 5.0))
        drawn = r._details[d.id].chunks[0]
        with self.p.edit("far line") as ed:
            ed.add(self.s1, M.Line((9.0, 6.0), (9.0, 7.0)))
        self.assertFalse(ink(r, self.s2, 7.0, 5.0))
        self.assertIs(r._details[d.id].chunks[0], drawn, "drawn again for a line it doesn't show")
        with self.p.edit("line") as ed:
            ed.add(self.s1, M.Line((3.0, 4.5), (5.0, 4.5)))
        self.assertTrue(ink(r, self.s2, 7.0, 5.0), "a line in its window isn't shown")
        drawn = r._details[d.id].chunks[0]
        e = next(x for x in self.s1.entities.values() if isinstance(x, M.Line) and
                 tuple(x.p1) == (3.0, 4.5))
        before = self.p.layers[e.layer].to_dict()
        with self.p.edit("color") as ed:
            ed.layer(e.layer, before, dict(before, color="#FF0000"))
        self.assertTrue(ink(r, self.s2, 7.0, 5.0))
        self.assertIsNot(r._details[d.id].chunks[0], drawn, "a layer changed isn't shown")
        self.p.undo()
        self.p.undo()
        self.assertFalse(ink(r, self.s2, 7.0, 5.0), "the line undone is still shown")


if __name__ == "__main__":
    unittest.main()
