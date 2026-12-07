"""A wire's gauge label is put clear of symbols, their drawing and pin texts (the owner, Dec
7 2026: "the label is overlapping with the schematic symbol", "16 AWG BLU/WHT" over a drive's
"Dig Com"), beside its number when there is room, else slid along the wire."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import wirelayers
from kanzonascad import wirenums


def overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


class GaugeLabelOffSymbolsTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("layers") as ed:
            wirelayers.add_preset(ed, self.p, ["24 VDC"])

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def symbol_box(self):
        return [e.bbox() for e in self.s.inserts()]

    def check(self, a, b, box_at):
        """A symbol whose box takes box_at (x0, y0, x1, y1), a 24 V wire a-b beside it (its
        gauge and color shown): the gauge label on none of it."""
        lt = self.win.library.get("symbol", "Pilot light")
        with self.p.edit("symbol and wire") as ed:
            d = M.ensure_block(ed, self.p, lt)
            ins = ed.add(self.s, M.Insert(d.name, (0.0, 0.0), defn=d, attrs={"TAG": "LT1"}))
            b0 = ins.bbox()
            # (moved so its box's corner is at box_at's)
            ed.change(self.s, ins.copy(pos=(box_at[0] - b0[0], box_at[1] - b0[1])))
            ed.add(self.s, M.Wire([a, b], layer="24VDC BLU", show_color=True))
        boxes = self.symbol_box()
        got = wirenums.gauge_labels(self.p, self.s)
        self.assertEqual(len(got), 1)
        for bx in boxes:
            self.assertFalse(overlap(got[0].bbox(), bx), (got[0].text, got[0].bbox(), bx))
        return got[0]

    def test_beside_the_number_onto_a_symbol(self):
        # (a level wire, the symbol just past the end of its number, under the wire: where
        # the label beside the number would go)
        with self.p.edit("probe") as ed:
            ed.add(self.s, M.Wire([(2.0, 5.0), (8.0, 5.0)], layer="24VDC BLU",
                                      show_color=True))
        nums = [t.bbox() for t in wirenums.labels(self.p, self.s)]
        g = wirenums.gauge_labels(self.p, self.s)[0].bbox()
        self.p.undo()
        self.assertTrue(nums)
        self.check((2.0, 5.0), (8.0, 5.0), (g[0], g[1]))

    def test_slid_along_off_a_symbol(self):
        # (an upright wire: the label across from the number, the symbol there)
        with self.p.edit("probe") as ed:
            ed.add(self.s, M.Wire([(4.0, 2.0), (4.0, 3.2)], layer="24VDC BLU", show_color=True))
        g = wirenums.gauge_labels(self.p, self.s)[0].bbox()
        self.p.undo()
        self.check((4.0, 2.0), (4.0, 3.2), (g[0], g[1]))

    def test_a_block_round_the_wire_doesnt_count(self):
        # (a frame put in as a block, the wire inside it: the label still beside the number)
        with self.p.edit("probe") as ed:
            ed.add(self.s, M.Wire([(2.0, 5.0), (8.0, 5.0)], layer="24VDC BLU", show_color=True))
        alone = wirenums.gauge_labels(self.p, self.s)[0]
        self.p.undo()
        frame = M.BlockDef("FRAME", entities=[M.Line((0.0, 0.0), (11.0, 0.0)),
                                              M.Line((11.0, 0.0), (11.0, 8.5)),
                                              M.Line((11.0, 8.5), (0.0, 8.5)),
                                              M.Line((0.0, 8.5), (0.0, 0.0))])
        with self.p.edit("frame") as ed:
            ed.block(frame)
            ed.add(self.s, M.Insert("FRAME", (0.0, 0.0), defn=self.p.blocks["FRAME"]))
            ed.add(self.s, M.Wire([(2.0, 5.0), (8.0, 5.0)], layer="24VDC BLU", show_color=True))
        got = wirenums.gauge_labels(self.p, self.s)[0]
        self.assertEqual((got.text, got.pos), (alone.text, alone.pos))


if __name__ == "__main__":
    unittest.main()
