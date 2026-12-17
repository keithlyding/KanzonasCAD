"""A symbol's attribute lines that sit one under another spread apart as their texts grow for
the sheet's scale (the owner, Dec 2026: MTR201's 0.75HP, 460VAC and 1.6FLA, turned with the
motor on a sheet at 1:2, printed over each other: their block's spots are 0.14" apart for 0.08"
text, and the texts grew to 0.16"). The line nearest the symbol stays; the others move away
from it by as much as the texts grew. Lines spaced well apart at their drawn size stay put."""
import unittest

from kanzonascad import model as M
from kanzonascad import geometry as G
from kanzonascad.model import Text

STACK = [("RATING", (1.5, -0.72)), ("VOLTAGE", (1.5, -0.8638)), ("AMPS", (1.5, -1.0017))]


def block(name, spots, height, angle=None):
    """angle: its texts' own angle, turned with the block's."""
    extra = {} if angle is None else {"angle": angle}
    return M.BlockDef(name, kind="symbol", entities=[M.Circle((0.0, 0.0), 0.5)],
                      pins=[{"name": "1", "pos": (0.0, 0.5)}],
                      tag_pos=(-1.0, 0.0), tag_height=0.1, prefix="MTR",
                      attr_texts=[dict({"attr": n, "pos": p, "height": height}, **extra)
                                  for n, p in spots])


VALUES = {"TAG": "MTR201", "RATING": "0.75HP", "VOLTAGE": "460VAC", "AMPS": "1.6FLA"}


def boxes(ins):
    out = {}
    for name, q, ang, a in ins.attr_spots():
        t = Text(q, ins.shown_value(name), a["height"] * ins.scale, ang,
                 a.get("align", "center"), a.get("valign", "baseline"))
        out[name] = t.bbox()
    return out


def overlap(b1, b2):
    return b1[0] < b2[2] and b2[0] < b1[2] and b1[1] < b2[3] and b2[1] < b1[3]


class GrownLinesSpreadTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        with self.p.edit("blocks") as ed:
            ed.block(block("MOTORX", STACK, 0.08))
            ed.block(block("MOTORT", [(n, (-p[1], p[0])) for n, p in STACK], 0.08, angle=90.0))
            ed.block(block("WIDEX", [("RATING", (1.5, -0.5)), ("VOLTAGE", (1.5, -1.0)),
                                     ("AMPS", (1.5, -1.5))], 0.08))
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, 0.5)

    def put(self, name, angle=0.0, attr_at=None):
        h = self.p.settings.get("tag_height") * self.s.k()
        with self.p.edit("put") as ed:
            return ed.add(self.s, M.Insert(name, (5.0, 5.0), angle=angle,
                                           defn=self.p.blocks[name], tag_h=h,
                                           attrs=dict(VALUES), attr_at=attr_at))

    def check_spread(self, ins, stack=STACK):
        b = boxes(ins)
        names = [n for n, _p in stack]
        for i, n in enumerate(names):
            for m in names[i + 1:]:
                self.assertFalse(overlap(b[n], b[m]), (n, m, b[n], b[m]))
        spots = {n: q for n, q, _a, _s in ins.attr_spots()}
        # (the line nearest the symbol stays at its spot; the next ones twice as far from it)
        first = ins.to_world(stack[0][1])
        self.assertLess(G.dist(spots["RATING"], first), 1e-9)
        for n, p in stack[1:]:
            drawn = ins.to_world(p)
            self.assertAlmostEqual(G.dist(spots[n], first), 2 * G.dist(drawn, first), places=6)

    def test_lines_at_their_spots_spread(self):
        self.check_spread(self.put("MOTORX"))

    def test_turned_lines_spread(self):
        ins = self.put("MOTORT")
        self.assertEqual({a for _n, _q, a, _s in ins.attr_spots()} - {0.0}, {90.0})
        self.check_spread(ins, [(n, (-p[1], p[0])) for n, p in STACK])

    def test_lines_dragged_together_spread(self):
        # (as the owner's MTR201: each dragged, with the motor turned to 270)
        at = {n: (p[0], p[1], 0.0) for n, p in STACK}
        ins = self.put("MOTORX", angle=270.0, attr_at=at)
        self.assertEqual({a for n, _q, a, _s in ins.attr_spots() if n != "TAG"}, {270.0})
        self.check_spread(ins)

    def test_lines_spaced_apart_stay(self):
        ins = self.put("WIDEX")
        for n, q, _a, _s in ins.attr_spots():
            if n == "TAG":
                continue
            p = dict([("RATING", (1.5, -0.5)), ("VOLTAGE", (1.5, -1.0)), ("AMPS", (1.5, -1.5))])[n]
            self.assertLess(G.dist(q, ins.to_world(p)), 1e-9)

    def test_at_one_to_one_nothing_moves(self):
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, 1.0)
        ins = self.put("MOTORX")
        for n, q, _a, _s in ins.attr_spots():
            if n == "TAG":
                continue
            self.assertLess(G.dist(q, ins.to_world(dict(STACK)[n])), 1e-9)


if __name__ == "__main__":
    unittest.main()
