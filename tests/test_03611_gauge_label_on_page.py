"""Gauge labels stay on the page: inside the border and its zone strips, off the title block
(the owner, Dec 11 2026, a photo of 2011 and 9016 coming in from arrows at the sheet's left
edge, their bundle's "14 AWG BLU/WHT, BLU" out over the row letters: "the wire gauge and color
label should avoid the border. It should treat inside the title block as page bounds")."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirenums


class GaugeLabelOnPageTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("layers") as ed:
            for name, color in (("24VDC BLU", "BLU"), ("24VDC BLU-WHT", "BLU/WHT")):
                ed.layer(name, None, M.Layer(name, "#0000ff", awg="14",
                                             wire_color=color).to_dict())
            ed.project_settings({"wire_color_shown": True})

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def boxes(self):
        out = [t.bbox() for t in wirenums.gauge_labels(self.p, self.s)]
        self.assertTrue(out)
        return out

    def inside(self, box, page):
        return page[0] <= box[0] and page[1] <= box[1] and box[2] <= page[2] and \
            box[3] <= page[3]

    def test_a_bundle_at_the_left_edge(self):
        x0, _y0, _x1, y1 = self.s.zone_frame()
        k = self.s.k()
        with self.p.edit("wires") as ed:
            # (two wires in from the left edge side by side, 1/4" apart, turning down a
            # little way, as the photo's: their label went 0.82" out past the border)
            for j, (lay, r) in enumerate((("24VDC BLU-WHT", 1.3), ("24VDC BLU", 1.1))):
                y = y1 - (1.0 + 0.25 * j) * k
                ed.add(self.s, M.Wire([(x0 + 0.25 * k, y), (x0 + r * k, y),
                                       (x0 + r * k, y - 0.6 * k)], layer=lay))
        page = self.s.zone_frame()
        for b in self.boxes():
            self.assertTrue(self.inside(b, page), (b, page))

    def test_off_the_title_block(self):
        from kanzonascad.sheetframe import title_block_rect
        tb = title_block_rect(self.p, self.s)
        if tb is None or self.s.reserve:
            self.skipTest("no corner title block on this sheet")
        k = self.s.k()
        with self.p.edit("wires") as ed:
            # (two wires side by side along the title block's top, ending over its corner)
            for j in range(2):
                y = tb[3] + (0.12 + 0.25 * j) * k
                ed.add(self.s, M.Wire([(tb[0] - 4.0 * k, y), (tb[2] - 0.2 * k, y)],
                                      layer="24VDC BLU"))
        for b in self.boxes():
            self.assertFalse(b[0] < tb[2] and b[2] > tb[0] and b[1] < tb[3] and b[3] > tb[1],
                             (b, tb))

    def test_a_label_longer_than_the_room_beside_its_wire(self):
        # (the sweep, 0.39, seed 12409, step 1544: texts sized for a scale six times the
        # sheet's, a bundle's label 11" long on a wire 2.6" in from the left edge: half of it
        # out past the border; slid onto the page)
        x0, _y0, _x1, y1 = self.s.zone_frame()
        k = self.s.k()
        self.s.text_scale_k = 6.0 * k
        with self.p.edit("wires") as ed:
            for j, (lay, r) in enumerate((("24VDC BLU-WHT", 1.3), ("24VDC BLU", 1.1))):
                y = y1 - (2.0 + 0.25 * j) * k
                ed.add(self.s, M.Wire([(x0 + 0.25 * k, y), (x0 + r * k, y),
                                       (x0 + r * k, y - 0.6 * k)], layer=lay))
        page = self.s.zone_frame()
        boxes = self.boxes()
        self.assertTrue(any(b[2] - b[0] > 2.0 * k for b in boxes), boxes)
        for b in boxes:
            self.assertTrue(self.inside(b, page), (b, page))

    def test_slid_wholly_onto_the_page_whatever_the_rounding(self):
        # (0.39's Windows build: a label slid onto the page came to rest at
        # 0.6249999999999996, the border at 0.625, so off_page still found it off the page)
        import random
        page = self.s.zone_frame()
        rnd = random.Random(39)
        for _ in range(2000):
            t = M.Text((page[0] - rnd.uniform(0.0, 3.0), rnd.uniform(page[1] + 1, page[3] - 1)),
                       "14 AWG BLU/WHT, BLU" * rnd.randint(1, 3), rnd.uniform(0.08, 0.4),
                       align=rnd.choice(("left", "center", "right")), valign="middle")
            if t.bbox()[2] - t.bbox()[0] >= page[2] - page[0]:
                continue
            moved = wirenums._onto_page(t, page, None)
            self.assertFalse(wirenums.off_page(moved.bbox(), page, None),
                             (t.pos, moved.bbox(), page))


if __name__ == "__main__":
    unittest.main()
